"""Send to Ableton: save stems as WAV files and write an Ableton Live Set with one track per stem.

The Live Set is built from the DefaultLiveSet.als that ships with the user's own Ableton Live
install (we never bundle Ableton's files). We keep its returns, main track and settings, drop its
demo MIDI/audio tracks, and add one audio track per stem with the stem placed at bar 1 of the
arrangement. Tempo comes from the `bpm` input, or is detected from the drums (or the full mix).
"""

from __future__ import annotations

import copy
import glob
import gzip
import math
import os
import re
import shutil
import subprocess
import sys
import wave
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import numpy as np

CATEGORY = "SongForge/DAW"

TIME_SIGNATURES = ["4/4", "3/4", "6/8", "2/4", "5/4", "7/8", "12/8"]
WARP_CHOICES = ["complex (follows tempo changes)", "beats (follows tempo changes)", "off (plays as recorded)"]
# Live's warp mode numbers: 0 Beats, 1 Tones, 2 Texture, 3 Re-Pitch, 4 Complex, 6 Complex Pro.
_WARP_MODE = {WARP_CHOICES[0]: 4, WARP_CHOICES[1]: 0, WARP_CHOICES[2]: 4}

# Track order and Live clip colours (indexes into Live's 70-colour palette) for common stem names.
_STEM_ORDER = ["vocals", "vocal", "lead", "backing", "drums", "drum", "percussion", "bass", "guitar", "piano",
               "keys", "synth", "strings", "brass", "woodwinds", "fx", "other", "instrumental", "accompaniment"]
_STEM_COLOR = {"vocals": 4, "vocal": 4, "lead": 4, "backing": 5, "drums": 26, "drum": 26, "percussion": 27,
               "bass": 14, "guitar": 9, "piano": 18, "keys": 18, "synth": 20, "strings": 12, "brass": 10,
               "woodwinds": 11, "fx": 23, "other": 22, "instrumental": 16, "accompaniment": 16}


# --------------------------------------------------------------------------------------------- audio

def to_channels_first(waveform: Any, batch_index: int = 0) -> np.ndarray:
    """ComfyUI AUDIO waveform (B, C, N) or Roformer stem (B, C, N)/(C, N) -> float32 (C, N)."""
    if hasattr(waveform, "detach"):
        waveform = waveform.detach().float().cpu().numpy()
    a = np.asarray(waveform, dtype=np.float32)
    if a.ndim == 3:
        a = a[min(batch_index, a.shape[0] - 1)]
    if a.ndim == 1:
        a = a[None]
    if a.ndim != 2:
        raise ValueError(f"Unexpected audio shape {a.shape}")
    return a


def write_wav(path: Path, data: np.ndarray, sample_rate: int, bits: int = 24) -> None:
    """Write (C, N) float audio as 16- or 24-bit PCM WAV (stdlib only)."""
    x = np.ascontiguousarray(np.clip(np.nan_to_num(data.T), -1.0, 1.0))  # (N, C)
    if bits == 16:
        raw = (x * 32767.0).round().astype("<i2").tobytes()
    else:
        i = (x * 8388607.0).round().astype("<i4")
        raw = i.view(np.uint8).reshape(-1, 4)[:, :3].tobytes()
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(x.shape[1])
        w.setsampwidth(bits // 8)
        w.setframerate(int(sample_rate))
        w.writeframes(raw)


def _onset_envelope(mono: np.ndarray, sr: int, hop: int = 512, n_fft: int = 2048) -> tuple[np.ndarray, float]:
    """Spectral-flux onset strength per frame and the frame rate."""
    target = 22050
    if sr > target * 1.5:  # cheap anti-aliased decimation to ~22 kHz
        k = int(sr // target)
        n = len(mono) // k * k
        mono = mono[:n].reshape(-1, k).mean(axis=1)
        sr = sr / k
    if len(mono) < n_fft * 4:
        return np.zeros(0), sr / hop
    frames = np.lib.stride_tricks.sliding_window_view(mono, n_fft)[::hop]
    spec = np.abs(np.fft.rfft(frames * np.hanning(n_fft), axis=1))
    spec = np.log1p(100.0 * spec[:, : n_fft // 4])  # up to ~5.5 kHz is plenty for beats
    flux = np.maximum(0.0, np.diff(spec, axis=0)).sum(axis=1)
    if flux.size > 32:  # remove slow loudness changes
        kernel = np.ones(16) / 16
        flux = np.maximum(0.0, flux - np.convolve(flux, kernel, mode="same"))
    return flux.astype(np.float64), sr / hop


def detect_bpm(mono: np.ndarray, sr: int, lo: float = 70.0, hi: float = 180.0) -> float:
    """Estimate a song's tempo (BPM) from audio; 0.0 when there's too little rhythm to tell."""
    env, fps = _onset_envelope(np.asarray(mono, dtype=np.float64), int(sr))
    if env.size < 64 or not np.any(env):
        return 0.0
    g = np.exp(-0.5 * (np.arange(-4, 5) / 1.5) ** 2)  # soften frame quantisation of the onsets
    env = np.convolve(env, g / g.sum(), mode="same")
    env = env - env.mean()
    n = env.size
    spec = np.fft.rfft(env, 2 * n)
    ac = np.fft.irfft(spec * np.conj(spec))[:n]
    if ac[0] <= 0:
        return 0.0
    ac = ac / ac[0]
    idx = np.arange(n)

    def comb(bpm: float, beats: int) -> float:
        """Mean autocorrelation at 1..beats beat periods: sharp around the true tempo."""
        lag = 60.0 * fps / bpm
        k = np.arange(1, beats + 1) * lag
        k = k[k < n * 0.5]
        return float(np.interp(k, idx, ac).mean()) if k.size else -1.0

    def prior(bpm: float) -> float:  # lean a little towards ~120 BPM to settle half/double time
        return 0.1 * math.log2(bpm / 120.0) ** 2

    coarse = np.arange(lo, hi + 0.01, 0.25)
    scores = [comb(b, 8) - prior(b) for b in coarse]
    best = float(coarse[int(np.argmax(scores))])
    for beats, span, step in ((32, 0.03, 0.02), (128, 0.004, 0.002)):
        fine = np.arange(best * (1 - span), best * (1 + span), step)
        best = float(fine[int(np.argmax([comb(b, beats) for b in fine]))])
    # Half/double time: keep whichever octave scores best (with the same small lean to 120).
    options = [b for b in (best, best * 2, best / 2) if lo <= b <= hi]
    best = max(options, key=lambda b: comb(b, 32) - prior(b))
    if abs(best - round(best)) < 0.2:  # generated songs are almost always a whole BPM
        best = float(round(best))
    return round(best, 2)


# ------------------------------------------------------------------------------------- Live template

def find_live_template(explicit: str = "") -> Path | None:
    """The DefaultLiveSet.als of the newest Ableton Live installed here (or the given file)."""
    if explicit.strip():
        p = Path(explicit.strip().strip('"')).expanduser()
        if p.is_dir():
            p = p / "DefaultLiveSet.als"
        return p if p.is_file() else None
    patterns = []
    if sys.platform == "win32":
        for base in {os.environ.get("ProgramData", r"C:\ProgramData"), r"C:\ProgramData"}:
            patterns.append(os.path.join(base, "Ableton", "Live *", "Resources", "Builtin", "Templates",
                                         "DefaultLiveSet.als"))
    elif sys.platform == "darwin":
        for base in ("/Applications", os.path.expanduser("~/Applications")):
            patterns.append(os.path.join(base, "Ableton Live *.app", "Contents", "App-Resources", "Builtin",
                                         "Templates", "DefaultLiveSet.als"))
    found = [Path(f) for pat in patterns for f in glob.glob(pat)]

    def version_key(p: Path):
        m = re.search(r"Live (\d+)", str(p))
        return (int(m.group(1)) if m else 0, "Suite" in str(p), str(p))

    return max(found, key=version_key) if found else None


def _num(x: float) -> str:
    return repr(float(x)) if not float(x).is_integer() else str(int(x))


def _el(parent: ET.Element, path: str) -> ET.Element | None:
    return parent.find(path)


def _set(parent: ET.Element, path: str, value: Any) -> None:
    e = parent.find(path)
    if e is not None:
        e.set("Value", value if isinstance(value, str) else (_num(value) if isinstance(value, float) else
                                                              str(value).lower() if isinstance(value, bool)
                                                              else str(value)))


def _time_signature_value(ts: str) -> tuple[int, int, int]:
    num, den = (int(v) for v in ts.split("/"))
    return num, den, (num - 1) + 99 * int(round(math.log2(den)))


def _audio_clip_xml(t: dict, bpm: float, ts: tuple[int, int, int], live_major: int) -> ET.Element:
    seconds, beats = t["seconds"], t["seconds"] * bpm / 60.0
    warped = t["warp_mode"] is not None
    loop_end = beats if warped else seconds  # unwarped clips keep loop/markers in seconds
    num, den, _ = ts
    keyed = ('<IsInKey Value="false" /><ScaleInformation><Root Value="0" /><Name Value="0" /></ScaleInformation>'
             if live_major >= 12 else "")
    xml = f"""<AudioClip Id="0" Time="0">
<LomId Value="0" /><LomIdView Value="0" />
<CurrentStart Value="0" /><CurrentEnd Value="{_num(beats)}" />
<Loop><LoopStart Value="0" /><LoopEnd Value="{_num(loop_end)}" /><StartRelative Value="0" />
<LoopOn Value="false" /><OutMarker Value="{_num(loop_end)}" /><HiddenLoopStart Value="0" />
<HiddenLoopEnd Value="{_num(loop_end)}" /></Loop>
<Name Value="" /><Annotation Value="" /><Color Value="{t['color']}" />
<LaunchMode Value="0" /><LaunchQuantisation Value="0" />
<TimeSignature><TimeSignatures><RemoteableTimeSignature Id="0"><Numerator Value="{num}" />
<Denominator Value="{den}" /><Time Value="0" /></RemoteableTimeSignature></TimeSignatures></TimeSignature>
<Envelopes><Envelopes /></Envelopes>
<ScrollerTimePreserver><LeftTime Value="0" /><RightTime Value="{_num(loop_end)}" /></ScrollerTimePreserver>
<TimeSelection><AnchorTime Value="0" /><OtherTime Value="0" /></TimeSelection>
<Legato Value="false" /><Ram Value="false" /><GrooveSettings><GrooveId Value="-1" /></GrooveSettings>
<Disabled Value="false" /><VelocityAmount Value="0" />
<FollowAction><FollowTime Value="4" /><IsLinked Value="true" /><LoopIterations Value="1" />
<FollowActionA Value="4" /><FollowActionB Value="0" /><FollowChanceA Value="100" /><FollowChanceB Value="0" />
<JumpIndexA Value="1" /><JumpIndexB Value="1" /><FollowActionEnabled Value="false" /></FollowAction>
<Grid><FixedNumerator Value="1" /><FixedDenominator Value="16" /><GridIntervalPixel Value="20" />
<Ntoles Value="2" /><SnapToGrid Value="true" /><Fixed Value="false" /></Grid>
<FreezeStart Value="0" /><FreezeEnd Value="0" /><IsWarped Value="{str(warped).lower()}" />
<TakeId Value="0" />{keyed}
<AutomationEnvelopesListWrapper LomId="0" />
<SampleRef><FileRef><RelativePathType Value="1" /><RelativePath Value="" /><Path Value="" />
<Type Value="2" /><LivePackName Value="" /><LivePackId Value="" /><OriginalFileSize Value="{t['size']}" />
<OriginalCrc Value="0" /><SourceHint Value="" /></FileRef>
<LastModDate Value="{t['mtime']}" /><SourceContext /><SampleUsageHint Value="0" />
<DefaultDuration Value="{t['frames']}" /><DefaultSampleRate Value="{t['sample_rate']}" />
<SamplesToAutoWarp Value="0" /></SampleRef>
<Onsets><UserOnsets /><HasUserOnsets Value="false" /></Onsets>
<WarpMode Value="{t['warp_mode'] if warped else 4}" /><GranularityTones Value="30" /><GranularityTexture Value="65" />
<FluctuationTexture Value="25" /><TransientResolution Value="6" /><TransientLoopMode Value="2" />
<TransientEnvelope Value="100" /><ComplexProFormants Value="100" /><ComplexProEnvelope Value="128" />
<Sync Value="true" /><HiQ Value="true" /><Fade Value="true" />
<Fades><FadeInLength Value="0" /><FadeOutLength Value="0" /><ClipFadesAreInitialized Value="true" />
<CrossfadeInState Value="0" /><FadeInCurveSkew Value="0" /><FadeInCurveSlope Value="0" />
<FadeOutCurveSkew Value="0" /><FadeOutCurveSlope Value="0" /><IsDefaultFadeIn Value="true" />
<IsDefaultFadeOut Value="true" /></Fades>
<PitchCoarse Value="0" /><PitchFine Value="0" /><SampleVolume Value="1" />
<WarpMarkers><WarpMarker Id="0" SecTime="0" BeatTime="0" />
<WarpMarker Id="1" SecTime="{_num(seconds)}" BeatTime="{_num(beats)}" /></WarpMarkers>
<SavedWarpMarkersForStretched /><MarkersGenerated Value="false" /><IsSongTempoLeader Value="false" />
</AudioClip>"""
    clip = ET.fromstring(xml)
    _set(clip, "Name", t["name"])
    _set(clip, "SampleRef/FileRef/RelativePath", t["rel_path"])
    _set(clip, "SampleRef/FileRef/Path", t["abs_path"])
    return clip


def build_live_set(template: bytes, tracks: list[dict], bpm: float, time_signature: str = "4/4",
                   annotation: str = "") -> bytes:
    """Return a gzipped .als: the template with one audio track per entry of `tracks`.

    Each track dict: name, color, muted, warp_mode (int or None), abs_path, rel_path, seconds, frames,
    sample_rate, size, mtime.
    """
    raw = gzip.decompress(template) if template[:2] == b"\x1f\x8b" else template
    root = ET.fromstring(raw)
    if root.tag != "Ableton" or root.find("LiveSet") is None:
        raise ValueError("The template is not an Ableton Live Set")
    m = re.match(r"(\d+)", root.get("MinorVersion", ""))
    live_major = int(m.group(1)) if m else 12
    if live_major < 11:
        raise ValueError("Live 10 and older templates aren't supported (use Live 11 or 12)")
    ls = root.find("LiveSet")
    container = ls.find("Tracks")
    proto = container.find("AudioTrack")
    if proto is None:
        raise ValueError("The template has no audio track to copy")
    proto = copy.deepcopy(proto)
    for tr in [e for e in container if e.tag in ("AudioTrack", "MidiTrack", "GroupTrack")]:
        container.remove(tr)

    nxt = ls.find("NextPointeeId")
    next_id = int(nxt.get("Value", "0"))
    used_track_ids = [int(e.get("Id", "0")) for e in root.iter() if e.tag.endswith("Track") and e.get("Id")]
    track_id = max(used_track_ids + [0]) + 1
    ts = _time_signature_value(time_signature)

    for pos, t in enumerate(tracks):
        tr = copy.deepcopy(proto)
        tr.set("Id", str(track_id))
        track_id += 1
        for e in tr.iter():  # automation/modulation targets share one id space in the whole set
            if "Id" in e.attrib and (e.tag.endswith("Target") or e.tag == "Pointee"):
                e.set("Id", str(next_id))
                next_id += 1
        _set(tr, "Name/EffectiveName", t["name"])
        _set(tr, "Name/UserName", t["name"])
        _set(tr, "Color", t["color"])
        _set(tr, "TrackGroupId", -1)
        if t.get("muted"):
            _set(tr, "DeviceChain/Mixer/Speaker/Manual", False)
        events = tr.find("DeviceChain/MainSequencer/Sample/ArrangerAutomation/Events")
        if events is None:
            raise ValueError("The template's audio track has no arrangement lane")
        for old in list(events):
            events.remove(old)
        events.append(_audio_clip_xml(t, bpm, ts, live_major))
        container.insert(pos, tr)
    nxt.set("Value", str(next_id + 1000))

    main = ls.find("MainTrack")
    if main is None:
        main = ls.find("MasterTrack")
    if main is not None:
        _retarget(main, "Tempo", float(bpm))
        _retarget(main, "TimeSignature", ts[2])
    if annotation:
        _set(ls, "Annotation", annotation)
    _set(ls, "SelectedDocumentViewInMainWindow", 0)  # open in Arrangement (1 = Session)
    body = ET.tostring(root, encoding="unicode")
    return gzip.compress(('<?xml version="1.0" encoding="UTF-8"?>\n' + body).encode("utf-8"))


def _retarget(track: ET.Element, param: str, value: float | int) -> None:
    """Set a main-track parameter and the first point of its automation envelope."""
    p = track.find(f".//{param}")
    if p is None:
        return
    _set(p, "Manual", value)
    target = p.find("AutomationTarget")
    if target is None:
        return
    for env in track.iter("AutomationEnvelope"):
        pid = env.find("EnvelopeTarget/PointeeId")
        if pid is not None and pid.get("Value") == target.get("Id"):
            for ev in env.iter():
                if ev.tag in ("FloatEvent", "EnumEvent"):
                    ev.set("Value", _num(value) if isinstance(value, float) else str(value))


# ------------------------------------------------------------------------------------------- helpers

def _safe(name: str, fallback: str = "SongForge") -> str:
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", str(name)).strip().strip(".")
    return re.sub(r"\s+", " ", s)[:80] or fallback


def _stem_rank(name: str) -> int:
    low = name.lower()
    for i, k in enumerate(_STEM_ORDER):
        if k in low:
            return i
    return len(_STEM_ORDER)


def _stem_color(name: str, i: int) -> int:
    low = name.lower()
    for k, c in _STEM_COLOR.items():
        if k in low:
            return c
    return (3 + 7 * i) % 70


def _pretty(name: str) -> str:
    name = str(name).replace("_", " ").strip()
    return name[:1].upper() + name[1:] if name else "Stem"


def _unique_dir(base: Path) -> Path:
    if not base.exists():
        return base
    i = 2
    while True:
        p = base.with_name(f"{base.name} {i}")
        if not p.exists():
            return p
        i += 1


def _check_space(folder: Path, need: int) -> None:
    """Fail early, with a useful message, when the drive can't hold the WAVs."""
    probe = folder
    while not probe.exists() and probe.parent != probe:
        probe = probe.parent
    try:
        free = shutil.disk_usage(probe).free
    except OSError:
        return
    if free < need + 50 * 1024 * 1024:
        raise OSError(
            f"Not enough space for the stems: they need about {need / 1e9:.2f} GB, but the drive of {probe} has "
            f"{free / 1e9:.2f} GB free. Free some space, set output_folder to a folder on another drive, "
            "or pick 16-bit.")


def _open_file(path: Path) -> str:
    try:
        if sys.platform == "win32":
            os.startfile(str(path))  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)])
        return "Opened in Ableton Live."
    except Exception as exc:  # pragma: no cover - depends on the desktop
        return f"Could not open it automatically ({exc}); double-click the .als file."


def _output_root() -> Path:
    try:
        import folder_paths  # type: ignore

        return Path(folder_paths.get_output_directory()) / "ableton"
    except Exception:
        return Path.cwd() / "output" / "ableton"


def roformer_installed() -> bool:
    """True when a ComfyUI-Roformer pack folder is among the custom nodes (for the free local stems)."""
    try:
        import folder_paths  # type: ignore

        roots = folder_paths.get_folder_paths("custom_nodes")
    except Exception:
        return False
    for root in roots:
        try:
            if any("roformer" in p.name.lower() and p.is_dir() and "melband" not in p.name.lower()
                   for p in Path(root).iterdir()):
                return True
        except OSError:
            continue
    return False


ROFORMER_HINT = ("Send to Ableton gets free local stems from the ComfyUI-Roformer pack, which isn't installed. "
                 "Install it with ComfyUI Manager (Custom Nodes Manager, search 'ComfyUI-Roformer') or "
                 "https://registry.comfy.org/nodes/comfyui-roformer and restart ComfyUI.")


def _startup_check() -> None:
    try:
        import folder_paths  # type: ignore  # noqa: F401
    except Exception:
        return  # not inside ComfyUI (tests, the standalone app)
    if not roformer_installed():
        print("[SongForge] " + ROFORMER_HINT)


_startup_check()


# ---------------------------------------------------------------------------------------------- node

class SongForgeSendToAbleton:
    """Save stems as WAVs and open them in Ableton Live as a ready Live Set (one track per stem)."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "project_name": ("STRING", {"default": "SongForge song",
                    "tooltip": "Name of the Live Set and its project folder. A connected 'title' wins."}),
                "bpm": ("FLOAT", {"default": 0.0, "min": 0.0, "max": 999.0, "step": 0.01,
                    "tooltip": "Song tempo. 0 = detect it from the drums (or the whole song). You can connect "
                               "Suno Analyze's bpm here."}),
                "time_signature": (TIME_SIGNATURES, {"default": "4/4"}),
                "warp": (WARP_CHOICES, {"default": WARP_CHOICES[0],
                    "tooltip": "Warped clips follow later tempo changes in Live. 'off' plays the files untouched."}),
                "bit_depth": (["24-bit", "16-bit"], {"default": "24-bit"}),
                "open_in_ableton": ("BOOLEAN", {"default": True,
                    "tooltip": "Open the new Live Set in Ableton Live when it's written."}),
            },
            "optional": {
                "stems": ("ROFORMER_STEMS", {"tooltip": "All stems from Roformer Separate (ComfyUI-Roformer pack)."}),
                "mix": ("AUDIO", {"tooltip": "The full song. Added as a muted 'Original mix' track for A/B."}),
                "audio_1": ("AUDIO", {"tooltip": "Any single stem, e.g. from Suno/Mozart stems or another splitter."}),
                "audio_2": ("AUDIO",),
                "audio_3": ("AUDIO",),
                "audio_4": ("AUDIO",),
                "audio_names": ("STRING", {"default": "",
                    "tooltip": "Track names for audio_1..audio_4, comma separated (e.g. 'Vocals, Drums')."}),
                "title": ("STRING", {"forceInput": True, "tooltip": "Song title, e.g. from Suno Load Audio."}),
                "key": ("STRING", {"forceInput": True,
                    "tooltip": "Musical key text (e.g. from Suno Analyze or Roformer Key Detect); goes in file names."}),
                "output_folder": ("STRING", {"default": "",
                    "tooltip": "Where to make the '<song> Project' folder. Empty = ComfyUI's output/ableton. "
                               "Use another drive when the output drive is short of space (a long song's "
                               "6 stems + mix at 24-bit/48 kHz are about 0.7 GB)."}),
                "ableton_template": ("STRING", {"default": "",
                    "tooltip": "Empty = Live's own DefaultLiveSet.als from your newest Ableton install. "
                               "Or a path to a Live 11/12 .als to start from."}),
            },
        }

    RETURN_TYPES = ("STRING", "STRING", "FLOAT")
    RETURN_NAMES = ("als_path", "folder", "bpm")
    OUTPUT_TOOLTIPS = ("The Live Set file (empty when no Ableton template was found).",
                       "The project folder with the Live Set and Samples/Imported/*.wav.",
                       "The tempo used (detected when the bpm input was 0).")
    FUNCTION = "run"
    CATEGORY = CATEGORY
    OUTPUT_NODE = True
    DESCRIPTION = ("Stems to Ableton Live: saves every stem as a WAV in an Ableton project folder (output/ableton) "
                   "and writes a Live Set with one track per stem, all starting at bar 1, with the song's tempo "
                   "set (detected when bpm is 0). Use local stems from Roformer Separate so no stem credits are "
                   "spent. Needs Ableton Live 11 or 12 installed for the .als; the WAVs are always written. Free.")

    def run(self, project_name: str, bpm: float, time_signature: str, warp: str, bit_depth: str,
            open_in_ableton: bool, stems: dict | None = None, mix: dict | None = None, audio_1=None,
            audio_2=None, audio_3=None, audio_4=None, audio_names: str = "", title: str | None = None,
            key: str | None = None, ableton_template: str = "", output_folder: str = ""):
        parts: list[tuple[str, np.ndarray, int]] = []
        if stems:
            rate = int(stems.get("sample_rate", 44100))
            for name, wav in (stems.get("stems") or {}).items():
                parts.append((_pretty(name), to_channels_first(wav), rate))
        parts.sort(key=lambda p: _stem_rank(p[0]))
        names = [n.strip() for n in (audio_names or "").split(",")]
        for i, a in enumerate((audio_1, audio_2, audio_3, audio_4)):
            if a:
                label = names[i] if i < len(names) and names[i] else f"Audio {i + 1}"
                parts.append((_pretty(label), to_channels_first(a["waveform"]), int(a["sample_rate"])))
        mix_part = (to_channels_first(mix["waveform"]), int(mix["sample_rate"])) if mix else None
        if not parts and not mix_part:
            hint = "" if roformer_installed() else " " + ROFORMER_HINT
            raise ValueError("Connect stems (from Roformer Separate) or at least one audio input." + hint)

        song = _safe((title or "").strip() or project_name)
        bpm = float(bpm or 0)
        detected = False
        if bpm <= 0:
            drums = next((p for p in parts if "drum" in p[0].lower()), None)
            if drums is not None:
                src, sr = drums[1], drums[2]
            elif mix_part is not None:
                src, sr = mix_part
            else:
                n = min(p[1].shape[1] for p in parts)
                src, sr = sum(p[1][:, :n] for p in parts if p[2] == parts[0][2]), parts[0][2]
            bpm = detect_bpm(src.mean(axis=0), sr)
            detected = True
            if bpm <= 0:
                bpm = 120.0
        bpm = max(20.0, min(999.0, bpm))

        key_text = _safe((key or "").split("(")[0].strip(), "") if key else ""
        tag = f"{_num(round(bpm, 2))} BPM" + (f" - {key_text}" if key_text else "")
        root = Path(output_folder.strip().strip('"')).expanduser() if output_folder and output_folder.strip() \
            else _output_root()
        project = _unique_dir(root / f"{song} Project")
        samples = project / "Samples" / "Imported"
        bits = 16 if bit_depth.startswith("16") else 24
        warp_mode = _WARP_MODE.get(warp) if not warp.startswith("off") else None

        entries = parts + ([("Original mix", mix_part[0], mix_part[1])] if mix_part else [])
        need = sum(d.shape[0] * d.shape[1] * bits // 8 + 1024 for _, d, _ in entries)
        _check_space(root, need)
        try:
            tracks = self._write_stems(entries, samples, project, song, tag, bits, warp_mode)
        except OSError:
            shutil.rmtree(project, ignore_errors=True)  # don't leave half a project behind
            raise

        lines = [f"Wrote {len(tracks)} WAV file(s) to {samples}",
                 f"Tempo: {_num(round(bpm, 2))} BPM" + (" (detected)" if detected else "") + f", {time_signature}"]
        als_path = ""
        tpl = find_live_template(ableton_template)
        if tpl is None:
            lines.append("No Ableton Live template found (is Live 11/12 installed?), so no Live Set was written. "
                         "Drag the WAVs into Live, or set ableton_template to a .als file.")
        else:
            note = f"Made by SongForge from '{song}'. {tag}."
            data = build_live_set(tpl.read_bytes(), tracks, bpm, time_signature, note)
            als = project / f"{song}.als"
            als.write_bytes(data)
            als_path = str(als)
            lines.append(f"Live Set: {als}  (template: {tpl})")
            if open_in_ableton:
                lines.append(_open_file(als))
        text = "\n".join(lines)
        print("[SongForge] " + text.replace("\n", "\n[SongForge] "))
        return {"ui": {"text": [text]}, "result": (als_path, str(project), float(round(bpm, 2)))}

    @staticmethod
    def _write_stems(entries, samples: Path, project: Path, song: str, tag: str, bits: int, warp_mode) -> list[dict]:
        tracks = []
        for i, (name, data, sr) in enumerate(entries):
            path = samples / f"{song} - {_safe(name, 'Stem')} - {tag}.wav"
            write_wav(path, data, sr, bits)
            st = path.stat()
            tracks.append({
                "name": name, "color": 69 if name == "Original mix" else _stem_color(name, i),
                "muted": name == "Original mix",
                "warp_mode": warp_mode,
                "abs_path": path.resolve().as_posix(), "rel_path": path.relative_to(project).as_posix(),
                "seconds": data.shape[1] / sr, "frames": int(data.shape[1]), "sample_rate": int(sr),
                "size": st.st_size, "mtime": int(st.st_mtime),
            })
        return tracks


NODE_CLASS_MAPPINGS = {"SongForgeSendToAbleton": SongForgeSendToAbleton}
NODE_DISPLAY_NAME_MAPPINGS = {"SongForgeSendToAbleton": "Send to Ableton"}
