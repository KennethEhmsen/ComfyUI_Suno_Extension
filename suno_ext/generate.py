"""Step 2 nodes: Simple-mode generation, waiting, and loading audio into ComfyUI.

Credit safety:
* Suno Generate (Simple) is the only node that spends credits (2 songs per call).
* Its idempotency key is derived from all inputs plus `run_number`. Re-running the
  same inputs (even after a ComfyUI restart, within Suno's 24 h window) returns the
  first result instead of charging again. Change `run_number` to make a new song.
* Suno Load Audio never spends download credits unless `allow_download_credit` is on.
* `run_number` is fixed by default on every paid node, so queueing a workflow again
  (also after a failed run) replays instead of paying again.
* `dry_run` checks the inputs and shows an estimated price and your balance, without
  calling the paid tool; nodes after it are skipped.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import time
from typing import Any
from urllib.parse import urlparse

import requests

from .mcp_client import MCPError, shared_client

CATEGORY = "Suno"
MAX_AUDIO_BYTES = 80 * 1024 * 1024
AUDIO_URL_KEYS = ("audio_url", "audio_url_mp3", "mp3_url", "stream_url", "url")


class SunoError(RuntimeError):
    pass


def log(text: str) -> None:
    """print() that can't fail on a Windows console that lacks a character (e.g. a Korean title)."""
    import sys
    enc = getattr(sys.stdout, "encoding", None) or "utf-8"
    print(text.encode(enc, "replace").decode(enc, "replace"))


# ----------------------------------------------------------------- helpers

def idempotency_key(payload: dict[str, Any], run_number: int) -> str:
    blob = json.dumps({"p": payload, "run": run_number}, sort_keys=True, ensure_ascii=False)
    return "comfyui-suno-" + hashlib.sha256(blob.encode()).hexdigest()[:40]


def extract_clip_ids(result: dict[str, Any]) -> list[str]:
    ids = result.get("clip_ids")
    if isinstance(ids, list) and ids:
        return [str(i) for i in ids]
    clips = result.get("clips")
    if isinstance(clips, list) and clips:
        out = [str(c.get("id")) for c in clips if isinstance(c, dict) and c.get("id")]
        if out:
            return out
    if result.get("id"):
        return [str(result["id"])]
    found = re.findall(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",
                       str(result.get("text") or ""))
    if found:
        return list(dict.fromkeys(found))
    raise SunoError(f"Suno's reply had no clip ids: {json.dumps(result)[:300]}")


def split_ids(text: str) -> list[str]:
    return [p.strip() for p in (text or "").replace("\n", ",").split(",") if p.strip()]


def clips_from_wait(result: dict[str, Any]) -> list[dict[str, Any]]:
    clips = result.get("clips")
    if isinstance(clips, list) and clips:
        return [c for c in clips if isinstance(c, dict)]
    return [result]


def is_settled(clip: dict[str, Any], until: str) -> bool:
    status = str(clip.get("status", "")).lower()
    if status in ("error", "failed") or clip.get("error"):
        return True
    if until == "complete":
        return status == "complete"
    return status in ("streaming", "complete")


def find_audio_url(clip: dict[str, Any]) -> str | None:
    for k in AUDIO_URL_KEYS:
        v = clip.get(k)
        if not (isinstance(v, str) and v.startswith("https://")):
            continue
        if k == "url" and not _looks_like_audio(v):
            continue
        return v
    return None


def _looks_like_audio(url: str) -> bool:
    path = urlparse(url).path.lower()
    return path.endswith((".mp3", ".wav", ".m4a", ".flac", ".ogg"))


def wait_for_clips(ids: list[str], until: str = "complete", max_wait_s: int = 600,
                   client=None, sleep=time.sleep) -> list[dict[str, Any]]:
    client = client or shared_client()
    deadline = time.monotonic() + max_wait_s
    clips: list[dict[str, Any]] = []
    while True:
        args: dict[str, Any] = {"until": until}
        if len(ids) == 1:
            args["id"] = ids[0]
        else:
            args["ids"] = ids[:12]
        clips = clips_from_wait(client.call_tool("audio-wait", args))
        if clips and all(is_settled(c, until) for c in clips):
            return clips
        if time.monotonic() >= deadline:
            states = ", ".join(f"{c.get('id', '?')}={c.get('status', '?')}" for c in clips)
            raise SunoError(f"Songs not ready after {max_wait_s} s ({states}). Run this node again to keep waiting.")
        sleep(2)


def decode_audio(data: bytes) -> dict[str, Any]:
    """Decode bytes into ComfyUI's AUDIO dict: {'waveform': [1, C, N] float tensor, 'sample_rate'}."""
    import av  # bundled with ComfyUI
    import numpy as np

    with av.open(io.BytesIO(data)) as container:
        stream = container.streams.audio[0]
        sample_rate = stream.codec_context.sample_rate or stream.rate
        chunks = []
        for frame in container.decode(stream):
            arr = frame.to_ndarray()
            if arr.dtype.kind == "i":
                arr = arr.astype(np.float32) / float(np.iinfo(arr.dtype).max)
            else:
                arr = arr.astype(np.float32)
            if frame.format.is_packed:
                channels = len(frame.layout.channels)
                arr = arr.reshape(-1, channels).T
            chunks.append(arr)
    if not chunks:
        raise SunoError("The downloaded audio contained no samples.")
    wave = np.concatenate(chunks, axis=1)
    try:
        import torch

        tensor = torch.from_numpy(wave).unsqueeze(0)
    except ImportError:  # tests outside ComfyUI
        tensor = wave[None, ...]
    return {"waveform": tensor, "sample_rate": int(sample_rate)}


def fetch_bytes(url: str, http=None) -> bytes:
    http = http or requests
    if not url.startswith("https://"):
        raise SunoError("Refusing to download audio from a non-HTTPS address.")
    try:
        with http.get(url, stream=True, timeout=(10, 120)) as res:
            if res.status_code != 200:
                raise SunoError(f"Audio download failed (HTTP {res.status_code}).")
            buf = io.BytesIO()
            for chunk in res.iter_content(1 << 16):
                buf.write(chunk)
                if buf.tell() > MAX_AUDIO_BYTES:
                    raise SunoError("Audio file is larger than 80 MB; refusing to load it.")
            return buf.getvalue()
    except requests.RequestException as exc:
        raise SunoError(f"Audio download failed ({type(exc).__name__}).") from None


# Suno's MCP tools don't quote prices, so these are suno.com's usual prices (credits).
# Max Mode costs a multiple; MIDI is free for Get Stems stems and repeats.
PRICE_ESTIMATES = {
    "audio-create": 10,             # one run = 2 songs
    "audio-extensions-create": 10,  # 2 extensions
    "audio-covers-create": 10,      # 2 covers
    "audio-stems-create:two": 10,   # 5 per take, 2 takes
    "audio-stems-create:twelve": 50,  # 25 per take, 2 takes
    "audio-mashups-create": 10,     # 2 songs
    "sounds-create": 2,             # 1 per sound, 2 sounds
    "audio-midi": 10,               # free for Get Stems stems and repeats
}


def skip_output():
    """Output for a dry run: ComfyUI's ExecutionBlocker(None) quietly skips every node fed by it.
    Outside ComfyUI (tests) it is an empty string."""
    try:
        from comfy_execution.graph import ExecutionBlocker  # type: ignore
        return ExecutionBlocker(None)
    except Exception:
        return ""


def credit_balance(client=None) -> Any:
    """Credits left from account-usage, or None when it can't be read."""
    from .nodes import _find  # late import: nodes imports this module
    try:
        usage = (client or shared_client()).call_tool("account-usage")
    except MCPError:
        return None
    remember_models(usage)
    return _find(usage, "credits_remaining", "credits_left", "credits", "total_credits_left", "remaining_credits")


def dry_run_text(price_key: str, label: str, client=None) -> str:
    price = PRICE_ESTIMATES.get(price_key)
    balance = credit_balance(client)
    text = f"Dry run, nothing created or charged. {label} would cost about " \
           + (f"{price} credits" if price else "an unknown number of credits") \
           + " (suno.com's usual price; Suno doesn't quote it in advance)."
    text += f" Credits left: {balance if balance is not None else 'unknown'}."
    if isinstance(balance, (int, float)) and price and balance < price:
        text += " That is not enough for this run."
    text += " Nodes after this one are skipped."
    print(f"[Suno] {text}")
    return text


MODELS_FILE = "account.json"


def remember_models(usage: dict[str, Any]) -> None:
    """Keep the plan's allowed model labels (from account-usage) so a typo is caught for free."""
    from .nodes import _find
    from . import storage
    models = _find(usage, "allowed_models", "model_labels")
    if not isinstance(models, list):
        return
    labels = [str(m.get("label") or m.get("name") or m.get("id")) if isinstance(m, dict) else str(m) for m in models]
    path = storage.config_dir() / MODELS_FILE
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"allowed_models": labels, "saved_at": int(time.time())}, indent=2),
                        encoding="utf-8")
    except OSError:
        pass


def allowed_models() -> list[str]:
    from . import storage
    try:
        data = json.loads((storage.config_dir() / MODELS_FILE).read_text(encoding="utf-8"))
        return [str(m) for m in data.get("allowed_models") or []]
    except (OSError, ValueError, AttributeError):
        return []


def check_model(model: str | None) -> None:
    allowed = allowed_models()
    if model and allowed and model not in allowed:
        raise SunoError(f"Model '{model}' isn't on your plan. Allowed: {', '.join(allowed)} "
                        "(leave model empty for your default; run Suno Account to refresh this list).")


def add_identity(args: dict[str, Any], voice_id: str = "", custom_model_id: str = "",
                 max_mode: bool = False) -> None:
    """voice_id / custom_model_id / max_mode, with Suno's rules checked before any credits are spent."""
    voice_id, custom_model_id = (voice_id or "").strip(), (custom_model_id or "").strip()
    if voice_id:
        args["voice_id"] = voice_id
    if custom_model_id:
        if args.get("model"):
            raise SunoError("Use either model or custom_model_id, not both.")
        if args.get("midi_upload_id"):
            raise SunoError("A custom model can't play a MIDI score.")
        args["custom_model_id"] = custom_model_id
    if max_mode:
        if "description" in args and not (args.get("lyrics") or args.get("style")):
            raise SunoError("Max Mode needs lyrics or a style; it doesn't work with a description alone.")
        args["max_mode"] = True


def create_songs(args: dict[str, Any], run_number: int, label: str = "Generate",
                 tool: str = "audio-create", dry_run: bool = False) -> dict[str, Any]:
    """Call a creation tool with a stable idempotency key; return ComfyUI's ui/result dict."""
    args = dict(args)
    check_model(args.get("model"))
    if dry_run:
        text = dry_run_text(tool, label)
        if args.get("max_mode"):
            text = text.replace(" Nodes after", " Max Mode is on, so the real price is a multiple of this. Nodes after")
        raw = json.dumps({"dry_run": True, "tool": tool, "arguments": args}, indent=2, ensure_ascii=False)
        return {"ui": {"text": [text]}, "result": (skip_output(), skip_output(), skip_output(), raw)}
    args["idempotency_key"] = idempotency_key({"tool": tool, **args}, run_number) \
        if tool != "audio-create" else idempotency_key(args, run_number)
    print(f"[Suno] {label}: creating songs (run_number {run_number})")
    try:
        result = shared_client().call_tool(tool, args)
    except MCPError as exc:
        msg = str(exc)
        if "403" in msg or "advanced" in msg.lower() or "grant" in msg.lower():
            msg += ("\nTip: exclude, vocal gender, weirdness, style influence and variety need "
                    "Suno's advanced controls on your plan. Clear them and try again.")
        raise SunoError(msg) from None
    ids = extract_clip_ids(result)
    print(f"[Suno] {label}: clip ids {ids}"
          + (" (replayed, no new charge)" if result.get("idempotency_replayed") else ""))
    raw = json.dumps(result, indent=2, ensure_ascii=False)
    text = f"Created {len(ids)} song(s): {', '.join(ids)}"
    return {"ui": {"text": [text]},
            "result": (",".join(ids), ids[0], ids[1] if len(ids) > 1 else "", raw)}


def pick_id(clip_ids: str, song: int) -> str:
    ids = split_ids(clip_ids)
    if not ids:
        raise SunoError("No clip id given.")
    return ids[min(max(int(song), 1), len(ids)) - 1]


RUN_NUMBER_FIXED = ("INT", {"default": 1, "min": 1, "max": 2**31 - 1,
                            "control_after_generate": "fixed",
                            "tooltip": "Same inputs + same number = same result, no new charge, also after "
                                       "a failed run. Change it (or set the control to 'increment') for a new one."})

DRY_RUN = ("BOOLEAN", {"default": False,
                       "tooltip": "On = check the inputs and show the estimated price and your credits. "
                                  "Nothing is created or charged, and the nodes after this one are skipped."})

TRISTATE = (["auto", "on", "off"], {"default": "auto"})
VOICE_INPUT = ("STRING", {"forceInput": True, "tooltip": "From Suno Voice: sing in this voice."})
CUSTOM_MODEL_INPUT = ("STRING", {"forceInput": True,
                                 "tooltip": "From Suno Custom Model. Leave model empty when you use one."})
MAX_MODE = ("BOOLEAN", {"default": False,
                        "tooltip": "suno.com's Max Mode: more consistent songs at a multiple of the price. "
                                   "Needs a plan with Max Mode."})
DURATION_STRICT = (TRISTATE[0], {"default": "auto",
                   "tooltip": "Only with duration_seconds. auto/on = Suno cuts the song at that length, so it can "
                              "end abruptly. off = the length is a soft target and the song can end naturally."})
DURATION_GUIDANCE = (TRISTATE[0], {"default": "auto",
                     "tooltip": "Only with duration_seconds. auto/on = AI-written lyrics are sized to the length. "
                                "off = lyrics ignore the length."})


def add_duration_options(args: dict[str, Any], duration_strict: str, duration_guidance: str) -> None:
    """Send duration_strict / duration_guidance only when set and only with a duration
    (Suno returns 400 otherwise). 'auto' sends nothing, so earlier runs keep their keys."""
    if "duration" not in args:
        return
    for key, value in (("duration_strict", duration_strict), ("duration_guidance", duration_guidance)):
        if value in ("on", "off"):
            args[key] = value == "on"

RUN_NUMBER_INPUT = RUN_NUMBER_FIXED  # kept for imports; every paid node now defaults to fixed


# ------------------------------------------------------------------ nodes

class SunoGenerateSimple:
    """Describe a song; Suno writes lyrics and style. Spends credits (2 songs per run)."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "description": ("STRING", {"multiline": True, "default": "An upbeat synthwave song about driving at night"}),
                "instrumental": ("BOOLEAN", {"default": False}),
                "run_number": RUN_NUMBER_FIXED,
            },
            "optional": {
                "model": ("STRING", {"default": "", "tooltip": "Leave empty for your plan's default model."}),
                "duration_seconds": ("INT", {"default": 0, "min": 0, "max": 360,
                                             "tooltip": "0 = let Suno choose. Otherwise 15-360."}),
                "title": ("STRING", {"default": ""}),
                "workspace_id": ("STRING", {"default": ""}),
                # New inputs go last, so workflows saved before them still line up.
                "duration_strict": DURATION_STRICT,
                "duration_guidance": DURATION_GUIDANCE,
                "dry_run": DRY_RUN,
                "voice_id": ("STRING", {"forceInput": True, "tooltip": "From Suno Voice: sing in this voice."}),
                "custom_model_id": ("STRING", {"forceInput": True,
                                    "tooltip": "From Suno Custom Model. Leave model empty when you use one."}),
                "midi_upload_id": ("STRING", {"forceInput": True,
                                   "tooltip": "From Suno MIDI Upload: the song plays this score (model v6-wild). "
                                              "The description can say how, or stay empty."}),
            },
        }

    RETURN_TYPES = ("STRING", "STRING", "STRING", "STRING")
    RETURN_NAMES = ("clip_ids", "clip_id_1", "clip_id_2", "raw_json")
    FUNCTION = "run"
    CATEGORY = CATEGORY
    OUTPUT_NODE = True
    DESCRIPTION = ("Creates songs from a description (Suno Simple mode). Spends Suno credits: 2 songs per run "
                   "(about 10 credits). Same inputs and run_number replay the same songs without a new charge; "
                   "change run_number for new songs.")

    def run(self, description: str, instrumental: bool, run_number: int, model: str = "",
            duration_seconds: int = 0, title: str = "", workspace_id: str = "",
            duration_strict: str = "auto", duration_guidance: str = "auto", dry_run: bool = False,
            midi_upload_id: str = "", voice_id: str = "", custom_model_id: str = ""):
        description = (description or "").strip()
        midi_upload_id = (midi_upload_id or "").strip()
        if not description and not instrumental and not midi_upload_id:
            raise SunoError("Write a description (or turn on instrumental).")
        if midi_upload_id and model.strip() and model.strip() != "v6-wild":
            raise SunoError("A MIDI score needs model v6-wild (or leave model empty).")
        if duration_seconds and not 15 <= duration_seconds <= 360:
            raise SunoError("duration_seconds must be 0 (auto) or 15-360.")
        args: dict[str, Any] = {"instrumental": bool(instrumental)}
        if description:
            args["description"] = description
        if model.strip():
            args["model"] = model.strip()
        if duration_seconds:
            args["duration"] = int(duration_seconds)
        if title.strip():
            args["title"] = title.strip()
        if workspace_id.strip():
            args["workspace_id"] = workspace_id.strip()
        add_duration_options(args, duration_strict, duration_guidance)
        if midi_upload_id:
            args["midi_upload_id"] = midi_upload_id
        add_identity(args, voice_id, custom_model_id)
        return create_songs(args, run_number, dry_run=dry_run)


class SunoWait:
    """Wait until songs are playable or complete. Spends no credits."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "clip_ids": ("STRING", {"forceInput": True}),
                "until": (["complete", "playable"], {"default": "complete"}),
                "max_wait_seconds": ("INT", {"default": 600, "min": 30, "max": 1800}),
            }
        }

    RETURN_TYPES = ("STRING", "STRING", "STRING")
    RETURN_NAMES = ("clip_ids", "summary", "clips_json")
    FUNCTION = "run"
    CATEGORY = CATEGORY
    OUTPUT_NODE = True

    def run(self, clip_ids: str, until: str, max_wait_seconds: int):
        print(f"[Suno] Wait: waiting until {until} for {clip_ids}")
        ids = split_ids(clip_ids)
        if not ids:
            raise SunoError("No clip ids given.")
        clips = wait_for_clips(ids, until, max_wait_seconds)
        lines = []
        for c in clips:
            dur = c.get("duration") or (c.get("metadata") or {}).get("duration")
            lines.append(f"{c.get('title') or c.get('id')}: {c.get('status')}"
                         + (f", {round(float(dur))} s" if dur else "")
                         + (f" - {c.get('song_url')}" if c.get("song_url") else ""))
        summary = "\n".join(lines)
        return {"ui": {"text": [summary]},
                "result": (",".join(ids), summary, json.dumps(clips, indent=2, ensure_ascii=False))}


_WIN_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


def _safe_name(text: str) -> str:
    """A file name that works on Windows: keeps letters of any language (Æblegrød), drops
    characters Windows forbids, and avoids reserved names such as CON."""
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "", text or "")
    name = re.sub(r"[^\w .()-]+", "", name).strip().strip(".").replace(" ", "_")
    name = name[:60].rstrip("._") or "suno"
    return f"_{name}" if name.upper() in _WIN_RESERVED else name


def _free_url_from_retrieve(cid: str, client, tries: int = 3, sleep=time.sleep) -> str | None:
    """audio-wait sometimes reports 'complete' before the free mp3 link shows up;
    ask audio-retrieve a few times before falling back to a paid download."""
    for attempt in range(tries):
        try:
            url = find_audio_url(client.call_tool("audio-retrieve", {"id": cid}))
        except MCPError:
            url = None
        if url:
            return url
        if attempt < tries - 1:
            sleep(3)
    print(f"[Suno] Load Audio: no free mp3 link for {cid}; asking for a download instead")
    return None


def save_to_output(data: bytes, title: str, clip_id: str, ext: str, song: int = 1,
                   subfolder: str = "suno") -> dict[str, str]:
    """Write the song to <output>/<subfolder> and return ComfyUI's file reference."""
    try:
        import folder_paths  # type: ignore
        out_dir = folder_paths.get_output_directory()
    except Exception:
        out_dir = "output"
    from pathlib import Path
    folder = Path(out_dir) / subfolder
    folder.mkdir(parents=True, exist_ok=True)
    filename = f"{_safe_name(title)}_{clip_id[:8]}-{song}.{ext}"
    (folder / filename).write_bytes(data)
    log(f"[{subfolder.capitalize()}] Load Audio: saved {folder / filename}")
    return {"filename": filename, "subfolder": subfolder, "type": "output"}


class SunoLoadAudio:
    """Load a finished Suno song as ComfyUI AUDIO (for Preview Audio / Save Audio)."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "clip_id": ("STRING", {"forceInput": True,
                    "tooltip": "One id, or the clip_ids list from Generate (then 'song' picks which)."}),
                "format": (["mp3", "wav"], {"default": "mp3"}),
                "allow_download_credit": ("BOOLEAN", {"default": False,
                    "tooltip": "If Suno says this download costs a download credit, only proceed when on."}),
            },
            "optional": {
                "song": ("INT", {"default": 1, "min": 1, "max": 24,
                                 "tooltip": "Which song when several ids come in (Suno makes 2 per run)."}),
                "save_file": ("BOOLEAN", {"default": True,
                                          "tooltip": "Save the song to output/suno and show a player on this node."}),
            },
        }

    RETURN_TYPES = ("AUDIO", "STRING")
    RETURN_NAMES = ("audio", "title")
    FUNCTION = "run"
    CATEGORY = CATEGORY
    OUTPUT_NODE = True

    def run(self, clip_id: str, format: str, allow_download_credit: bool,
            song: int = 1, save_file: bool = True):
        ids = split_ids(clip_id)
        if not ids:
            raise SunoError("No clip id given.")
        if song > len(ids):
            print(f"[Suno] Load Audio: song {song} asked for, but only {len(ids)} id(s) came in; loading song {len(ids)}")
        song = min(max(song, 1), len(ids))
        cid = ids[song - 1]
        print(f"[Suno] Load Audio: fetching {cid} as {format}")
        client = shared_client()
        clip = wait_for_clips([cid], "complete", 600, client)[0]
        if str(clip.get("status")).lower() in ("error", "failed"):
            raise SunoError(f"Suno reports this song failed: {clip.get('error') or clip.get('status')}")
        url = find_audio_url(clip) if format == "mp3" else None
        if format == "mp3" and not url:
            url = _free_url_from_retrieve(cid, client)
        if not url:
            args: dict[str, Any] = {"id": cid, "format": format}
            dl = client.call_tool("audio-download", args)
            if str(dl.get("status", "")).lower() == "requires_credit" or dl.get("requires_credit"):
                if not allow_download_credit:
                    raise SunoError("This download costs one Suno download credit. Turn on "
                                    "'allow_download_credit' to approve it.")
                args["confirm"] = True
                dl = client.call_tool("audio-download", args)
            for _ in range(5):
                if str(dl.get("status", "")).lower() != "processing":
                    break
                dl = client.call_tool("audio-download", args)
            url = dl.get("url") or find_audio_url(dl)
            if not url:
                raise SunoError(f"Suno gave no download address: {json.dumps(dl)[:300]}")
        data = fetch_bytes(url)
        title = str(clip.get("title") or cid)
        audio = decode_audio(data)
        ui: dict[str, Any] = {"text": [f"{title} ({cid})"]}
        if save_file:
            ext = "wav" if data[:4] == b"RIFF" else "mp3"
            # Name by the run's first id + song number, so song 1 and 2 sit side by side.
            ui["audio"] = [save_to_output(data, title, ids[0], ext, song)]
        return {"ui": ui, "result": (audio, title)}


NODE_CLASS_MAPPINGS = {
    "SunoGenerateSimple": SunoGenerateSimple,
    "SunoWait": SunoWait,
    "SunoLoadAudio": SunoLoadAudio,
}
NODE_DISPLAY_NAME_MAPPINGS = {
    "SunoGenerateSimple": "Suno Generate (Simple)",
    "SunoWait": "Suno Wait",
    "SunoLoadAudio": "Suno Load Audio",
}
