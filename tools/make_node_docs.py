"""Write the node reference (docs/nodes/suno.md and docs/nodes/mozart.md) from the nodes' own code.

Run: python tools/make_node_docs.py
A test (tests/test_docs.py) fails when the files are out of date, so run this after changing a node's inputs.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from suno_ext.nodes import NODE_CLASS_MAPPINGS as M, NODE_DISPLAY_NAME_MAPPINGS as N  # noqa: E402

DOCS = ROOT / "docs" / "nodes"

# Order of the sections in each file, by node category.
SECTIONS = {
    "suno": [
        ("Suno", "Sign-in, account and generation"),
        ("Suno/prompt helpers", "Prompt helpers"),
        ("Suno/edit", "Edit: extend, cover, stems, mashup, remix"),
        ("Suno/create", "Create: sounds, speech, MIDI"),
        ("Suno/library", "Library, uploads, voices and custom models"),
        ("Suno/analysis", "Analysis"),
    ],
    "mozart": [
        ("Mozart", "API key, account and generation (REST)"),
        ("Mozart/edit", "Edit: cover, section edit, stems, MIDI, master, upload"),
        ("Mozart/library", "Library and cover art"),
        ("Mozart/MCP (plan credits)", "Mozart through MCP (account sign-in, plan credits)"),
    ],
    "songforge": [
        ("SongForge/DAW", "DAW export"),
    ],
}

INTRO = {
    "songforge": ("SongForge nodes that work with any backend. In ComfyUI they are under **Add Node → SongForge**. "
                  "They spend no credits. See [Stems to Ableton Live](../ableton.md) for a walkthrough."),
    "suno": ("Every Suno node in SongForge, with its inputs and outputs. In ComfyUI the nodes are under "
             "**Add Node → Suno**. Hover over an input in ComfyUI to see the same tooltip as here.\n\n"
             "Sign in first with **Suno Sign In** (see [Suno sign-in](../suno-sign-in.md)). Nodes marked "
             "*spends credits* use your suno.com credits; see [Credits and cost safety](../credits-and-safety.md)."),
    "mozart": ("Every Mozart node in SongForge, with its inputs and outputs. In ComfyUI the nodes are under "
               "**Add Node → Mozart**. Hover over an input in ComfyUI to see the same tooltip as here.\n\n"
               "The REST nodes need an API key (see [Mozart setup](../mozart-setup.md)); the *MCP* nodes use "
               "your Mozart account sign-in instead. Nodes marked *spends credits* use Mozart credits; see "
               "[Credits and cost safety](../credits-and-safety.md)."),
}

PAID = {
    "SunoGenerateSimple", "SunoGenerateCustom", "SunoExtend", "SunoCover", "SunoStems", "SunoMashup", "SunoRemix",
    "SunoSounds", "SunoSpeech", "SunoMIDI",
    "MozartGenerate", "MozartInstrumentLoop", "MozartCover", "MozartEditSection", "MozartStems", "MozartMidi",
    "MozartMaster", "MozartMCPGenerate",
}


# Plain notes for outputs that many nodes share (nodes can override with OUTPUT_TOOLTIPS).
OUTPUT_NOTES = {
    "raw_json": "The service's full reply, for debugging or advanced use.",
    "summary": "Readable summary, also shown on the node.",
    "status": "Readable status, also shown on the node.",
    "clip_ids": "All new Suno song ids, comma separated. Connect to Load Audio, Wait, Extend, Cover, Stems...",
    "clip_id": "One Suno song id.",
    "clip_id_1": "The first song of the run.",
    "clip_id_2": "The second song of the run.",
    "song_ids": "All new Mozart song ids, comma separated.",
    "song_id": "One Mozart song id.",
    "song_id_1": "The first song of the run.",
    "song_id_2": "The second song of the run.",
    "job_id": "Mozart job id, for Mozart Wait.",
    "audio": "ComfyUI AUDIO, for Preview Audio, Save Audio or other audio nodes.",
    "signed_in": "True when signed in. Connect to the next nodes so they run after sign-in.",
    "has_key": "True when a key is available. Connect to the paid Mozart nodes so this node runs first.",
    "lyrics": "Lyrics text.",
    "style": "Style text.",
    "title": "Song title.",
    "exclude": "Exclude terms.",
}


def _cell(text) -> str:
    return " ".join(str(text).split()).replace("|", "\\|")


def _type_and_default(typ, opts):
    if isinstance(typ, list):
        shown = typ if len(typ) <= 60 else typ[:60] + [f"... {len(typ) - 60} more"]
        return "choice: " + ", ".join(f"`{_cell(v)}`" for v in shown), opts.get("default", typ[0] if typ else "")
    return f"`{typ}`", opts.get("default", "")


def _range(opts) -> str:
    parts = []
    if "min" in opts:
        parts.append(f"{opts['min']}")
    if "max" in opts:
        parts.append(f"{opts['max']}")
    return " to ".join(parts) if len(parts) == 2 else (f"from {parts[0]}" if parts else "")


def _default_text(typ, default, opts) -> str:
    if opts.get("forceInput") or typ in ("AUDIO", "IMAGE"):
        return "(connect)"
    if default == "" or default is None:
        return "(empty)"
    if isinstance(default, bool):
        return "on" if default else "off"
    text = _cell(default)
    if len(text) > 40:
        text = text[:37] + "..."
    return f"`{text}`"


def node_section(key: str) -> str:
    cls = M[key]
    spec = cls.INPUT_TYPES()
    desc = getattr(cls, "DESCRIPTION", None) or (cls.__doc__ or "").strip()
    lines = [f"### {N[key]}", "", f"`{key}`" + (" · **spends credits**" if key in PAID else " · free"), "",
             " ".join(desc.split()), ""]
    rows = []
    for group in ("required", "optional"):
        for name, (typ, *rest) in spec.get(group, {}).items():
            opts = rest[0] if rest else {}
            ttext, default = _type_and_default(typ, opts)
            note = opts.get("tooltip", "")
            rng = _range(opts)
            if rng:
                note = f"Range {rng}. {note}".strip()
            if group == "optional":
                note = f"Optional. {note}".strip()
            rows.append(f"| `{name}` | {ttext} | {_default_text(typ, default, opts)} | {_cell(note)} |")
    if rows:
        lines += ["**Inputs**", "", "| Input | Type | Default | Notes |", "| --- | --- | --- | --- |", *rows, ""]
    else:
        lines += ["**Inputs**: none.", ""]
    tips = getattr(cls, "OUTPUT_TOOLTIPS", None) or [""] * len(cls.RETURN_NAMES)
    lines += ["**Outputs**", "", "| Output | Type | Notes |", "| --- | --- | --- |"]
    for name, typ, tip in zip(cls.RETURN_NAMES, cls.RETURN_TYPES, tips):
        lines.append(f"| `{name}` | `{typ}` | {_cell(tip or OUTPUT_NOTES.get(name, ''))} |")
    lines.append("")
    return "\n".join(lines)


def build(backend: str) -> str:
    out = [f"# {'SongForge' if backend == 'songforge' else backend.capitalize()} node reference", "",
           "<!-- Generated by tools/make_node_docs.py from the node code. Don't edit by hand. -->", "",
           INTRO[backend], ""]
    toc, body = [], []
    for category, title in SECTIONS[backend]:
        keys = [k for k, c in M.items() if c.CATEGORY == category]  # registration order: the usual flow
        if not keys:
            continue
        toc.append(f"- **{title}**: " + ", ".join(N[k] for k in keys))
        body += [f"## {title}", "", f"Category in ComfyUI: `{category}`.", ""]
        body += [node_section(k) for k in keys]
    covered = {c for c, _ in SECTIONS[backend]}
    missing = sorted(k for k, c in M.items() if c.CATEGORY.split("/")[0].lower() == backend and c.CATEGORY not in covered)
    if missing:
        raise SystemExit(f"Add these categories to SECTIONS: {sorted({M[k].CATEGORY for k in missing})}")
    return "\n".join(out + ["## Contents", "", *toc, "", *body]).rstrip() + "\n"


def main(check: bool = False) -> int:
    stale = []
    for backend in SECTIONS:
        path = DOCS / f"{backend}.md"
        text = build(backend)
        if check:
            if not path.exists() or path.read_text(encoding="utf-8") != text:
                stale.append(path)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="\n")
            print(f"wrote {path.relative_to(ROOT)}")
    if stale:
        print("Out of date (run python tools/make_node_docs.py):", *stale, sep="\n  ")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(check="--check" in sys.argv))
