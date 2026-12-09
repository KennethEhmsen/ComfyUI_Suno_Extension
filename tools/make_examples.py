"""Build the example workflows from the nodes' own INPUT_TYPES (run: python tools/make_examples.py)."""
import json
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from suno_ext.nodes import NODE_CLASS_MAPPINGS as M  # noqa: E402


# Nodes from other packs used in the examples, and the Registry id of their pack.
# ComfyUI's "missing nodes" dialog and the Manager use cnr_id / aux_id to offer installing the pack.
ROFORMER = {"cnr_id": "comfyui-roformer", "ver": "1.1.0", "aux_id": "StanShumsky/ComfyUI-Roformer"}
FOREIGN_PACKS = {"RoformerLoader": ROFORMER, "RoformerSeparate": ROFORMER}


class WF:
    def __init__(self):
        self.nodes, self.links = [], []

    def node(self, ntype, pos, values=None, size=(360, 260)):
        cls = M[ntype]
        spec = cls.INPUT_TYPES()
        values = values or {}
        inputs, wv = [], []
        for group in ("required", "optional"):
            for name, (typ, *rest) in spec.get(group, {}).items():
                opts = rest[0] if rest else {}
                t = "COMBO" if isinstance(typ, list) else typ
                entry = {"localized_name": name, "name": name, "type": t, "link": None}
                if not opts.get("forceInput"):
                    entry["widget"] = {"name": name}
                    default = values.get(name, opts.get("default", typ[0] if isinstance(typ, list) else ""))
                    wv.append(default)
                    if opts.get("control_after_generate"):
                        wv.append(values.get(name + "__control", opts["control_after_generate"]))
                inputs.append(entry)
        outputs = [{"localized_name": n, "name": n, "type": t, "links": None}
                   for n, t in zip(cls.RETURN_NAMES, cls.RETURN_TYPES)]
        nid = len(self.nodes) + 1
        self.nodes.append({"id": nid, "type": ntype, "pos": list(pos), "size": list(size), "flags": {},
                           "order": nid - 1, "mode": 0, "inputs": inputs, "outputs": outputs,
                           "properties": {"Node name for S&R": ntype}, "widgets_values": wv})
        return nid

    def foreign(self, ntype, pos, inputs, outputs, widgets_values, size=(320, 130)):
        """A node from another pack (not in our NODE_CLASS_MAPPINGS), e.g. ComfyUI-Roformer."""
        nid = len(self.nodes) + 1
        self.nodes.append({"id": nid, "type": ntype, "pos": list(pos), "size": list(size), "flags": {},
                           "order": nid - 1, "mode": 0,
                           "inputs": [{"localized_name": n, "name": n, "type": t, "link": None} for n, t in inputs],
                           "outputs": [{"localized_name": n, "name": n, "type": t, "links": None} for n, t in outputs],
                           "properties": {"Node name for S&R": ntype, **FOREIGN_PACKS.get(ntype, {})},
                           "widgets_values": list(widgets_values)})
        return nid

    def link(self, src, out_name, dst, in_name):
        s, d = self.nodes[src - 1], self.nodes[dst - 1]
        oi = next(i for i, o in enumerate(s["outputs"]) if o["name"] == out_name)
        ii = next(i for i, x in enumerate(d["inputs"]) if x["name"] == in_name)
        lid = len(self.links) + 1
        typ = s["outputs"][oi]["type"]
        self.links.append([lid, src, oi, dst, ii, typ])
        s["outputs"][oi]["links"] = (s["outputs"][oi]["links"] or []) + [lid]
        d["inputs"][ii]["link"] = lid

    def dump(self, path):
        data = {"id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"{path.parent.name}/{path.name}")), "revision": 0,
                "last_node_id": len(self.nodes), "last_link_id": len(self.links),
                "nodes": self.nodes, "links": self.links, "groups": [], "config": {},
                "extra": {"ds": {"scale": 1, "offset": [0, 0]}}, "version": 0.4}
        # ComfyUI's template browser only lists example_workflows/*.json (no subfolders), so the
        # backend goes into the file name: example_workflows/suno-01-simple-song.json.
        path = ROOT / "example_workflows" / f"{path.parent.name}-{path.name}"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def simple():
    w = WF()
    gen = w.node("SunoGenerateSimple", (0, 0), {
        "description": "An upbeat synthwave song about driving through a neon city at night"}, (380, 320))
    a = w.node("SunoLoadAudio", (440, 0), {"song": 1}, (340, 220))
    b = w.node("SunoLoadAudio", (440, 280), {"song": 2}, (340, 220))
    w.link(gen, "clip_ids", a, "clip_id")
    w.link(gen, "clip_ids", b, "clip_id")
    w.dump(ROOT / "examples" / "suno" / "01-simple-song.json")


def custom():
    w = WF()
    rec = w.node("SunoGenreRecipe", (0, 0), {"recipe": "Hypnotic trance - Subharmonic Orbit"}, (340, 140))
    gen = w.node("SunoGenerateCustom", (400, 0), {}, (400, 560))
    chk = w.node("SunoPromptCheck", (400, 700), {}, (400, 200))
    a = w.node("SunoLoadAudio", (860, 0), {"song": 1}, (340, 220))
    b = w.node("SunoLoadAudio", (860, 280), {"song": 2}, (340, 220))
    for out, inp in (("lyrics", "lyrics"), ("style", "style"), ("title", "title"), ("exclude", "exclude")):
        w.link(rec, out, gen, inp)
    for out in ("lyrics", "style", "exclude"):
        w.link(rec, out, chk, out)
    w.link(gen, "clip_ids", a, "clip_id")
    w.link(gen, "clip_ids", b, "clip_id")
    w.dump(ROOT / "examples" / "suno" / "02-custom-recipe.json")


def builders():
    w = WF()
    s1 = w.node("SunoLyricsSection", (0, 0), {"section": "Intro", "delivery": "Spoken Word",
                                              "text": "The room remembers.\nThe floor replies."}, (340, 260))
    s2 = w.node("SunoLyricsSection", (0, 300), {"section": "Build", "text": ""}, (340, 260))
    s3 = w.node("SunoLyricsSection", (0, 600), {"section": "Drop", "qualifier": "kick and sub", "text": ""}, (340, 260))
    s4 = w.node("SunoLyricsSection", (0, 900), {"section": "Outro", "text": ""}, (340, 260))
    st = w.node("SunoStyleBuilder", (400, 0), {
        "genre": "warehouse techno", "bpm": 142, "mood": "cold and mechanical",
        "groove": "short four-on-the-floor kick, swung closed hats, metallic rim shots",
        "bass": "centered sub rumble with a controlled tail", "lead": "two-note filtered stab",
        "vocals": "short dry spoken line", "arrangement": "drum-led DJ intro and outro, stripped break before the kick returns",
    }, (400, 480))
    gen = w.node("SunoGenerateCustom", (860, 0), {"title": "Concrete Signal",
                                                  "exclude": "festival supersaw leads, trap hi-hat rolls"}, (400, 560))
    chk = w.node("SunoPromptCheck", (860, 700), {}, (400, 200))
    a = w.node("SunoLoadAudio", (1320, 0), {"song": 1}, (340, 220))
    w.link(s1, "lyrics", s2, "lyrics_in")
    w.link(s2, "lyrics", s3, "lyrics_in")
    w.link(s3, "lyrics", s4, "lyrics_in")
    w.link(s4, "lyrics", gen, "lyrics")
    w.link(st, "style", gen, "style")
    w.link(s4, "lyrics", chk, "lyrics")
    w.link(st, "style", chk, "style")
    w.link(gen, "clip_ids", a, "clip_id")
    w.dump(ROOT / "examples" / "suno" / "03-custom-builders.json")


def extend():
    w = WF()
    gen = w.node("SunoGenerateSimple", (0, 0), {
        "description": "A warm lo-fi hip hop beat for late-night study", "instrumental": True}, (380, 320))
    ext = w.node("SunoExtend", (440, 0), {"song": 1, "style": "add a mellow piano solo"}, (380, 520))
    full = w.node("SunoFullSong", (880, 0), {"song": 1}, (300, 120))
    a = w.node("SunoLoadAudio", (1240, 0), {"song": 1}, (340, 220))
    w.link(gen, "clip_ids", ext, "clip_id")
    w.link(ext, "clip_ids", full, "clip_id")
    w.link(full, "clip_id", a, "clip_id")
    w.dump(ROOT / "examples" / "suno" / "04-extend.json")


def stems():
    w = WF()
    gen = w.node("SunoGenerateSimple", (0, 0), {
        "description": "An upbeat synthwave song about driving through a neon city at night"}, (380, 320))
    st = w.node("SunoStems", (440, 0), {"song": 1, "mode": "two"}, (360, 260))
    pv = w.node("SunoPickStem", (860, 0), {"part": "vocals", "take": 1}, (300, 130))
    pi = w.node("SunoPickStem", (860, 200), {"part": "instrumental", "take": 1}, (300, 130))
    a = w.node("SunoLoadAudio", (1220, 0), {"song": 1}, (340, 220))
    b = w.node("SunoLoadAudio", (1220, 280), {"song": 1}, (340, 220))
    w.link(gen, "clip_ids", st, "clip_id")
    w.link(st, "stems_json", pv, "stems_json")
    w.link(st, "stems_json", pi, "stems_json")
    w.link(pv, "clip_id", a, "clip_id")
    w.link(pi, "clip_id", b, "clip_id")
    w.dump(ROOT / "examples" / "suno" / "05-stems.json")


def mozart_song():
    w = WF()
    key = w.node("MozartApiKey", (0, 0), {}, (340, 160))
    acc = w.node("MozartAccount", (0, 200), {}, (340, 200))
    gen = w.node("MozartGenerate", (400, 0), {
        "prompt": "An upbeat synthwave song about driving through a neon city at night, "
                  "gated drums, warm analog bass, female vocals", "duration_seconds": 0}, (400, 460))
    a = w.node("MozartLoadAudio", (860, 0), {"song": 1}, (340, 220))
    b = w.node("MozartLoadAudio", (860, 280), {"song": 2}, (340, 220))
    w.link(key, "has_key", acc, "has_key")
    w.link(key, "has_key", gen, "has_key")
    w.link(gen, "song_ids", a, "song_id")
    w.link(gen, "song_ids", b, "song_id")
    w.dump(ROOT / "examples" / "mozart" / "01-song.json")


def mozart_stems():
    w = WF()
    key = w.node("MozartApiKey", (0, 0), {}, (340, 160))
    gen = w.node("MozartGenerate", (0, 220), {
        "prompt": "An indie pop song with a clear female lead vocal singing about summer nights, acoustic guitar, light drums"}, (400, 460))
    w.link(key, "has_key", gen, "has_key")
    st = w.node("MozartStems", (460, 0), {"song": 1, "mode": "twoStem"}, (360, 240))
    v = w.node("MozartLoadStem", (880, 0), {"label": "vocals"}, (320, 160))
    i = w.node("MozartLoadStem", (880, 220), {"label": "instrumental"}, (320, 160))
    w.link(gen, "song_ids", st, "song_id")
    w.link(key, "has_key", st, "has_key")
    w.link(st, "stems_json", v, "stems_json")
    w.link(st, "stems_json", i, "stems_json")
    w.dump(ROOT / "examples" / "mozart" / "02-stems.json")


def library():
    w = WF()
    lib = w.node("SunoLibrary", (0, 0), {"source": "my songs", "limit": 10, "pick": 1}, (380, 360))
    info = w.node("SunoSongInfo", (440, 0), {"song": 1}, (340, 200))
    a = w.node("SunoLoadAudio", (440, 260), {"song": 1}, (340, 220))
    w.link(lib, "clip_id", info, "clip_id")
    w.link(lib, "clip_id", a, "clip_id")
    w.dump(ROOT / "examples" / "suno" / "06-library.json")


def upload_cover():
    w = WF()
    up = w.node("SunoUploadAudio", (0, 0), {"title": "My demo", "file_path": "my-demo.mp3"}, (380, 220))
    cov = w.node("SunoCover", (440, 0), {"song": 1, "style": "acoustic folk, warm upright bass, brushed snare",
                                         "dry_run": True}, (400, 560))
    a = w.node("SunoLoadAudio", (900, 0), {"song": 1}, (340, 220))
    w.link(up, "clip_id", cov, "clip_id")
    w.link(cov, "clip_ids", a, "clip_id")
    w.dump(ROOT / "examples" / "suno" / "07-upload-cover.json")


def analyze():
    w = WF()
    lib = w.node("SunoLibrary", (0, 0), {"source": "my songs", "limit": 5, "pick": 1}, (380, 360))
    a = w.node("SunoAnalyze", (440, 0), {"song": 1}, (360, 200))
    t = w.node("SunoLyricTiming", (440, 240), {"song": 1}, (360, 200))
    q = w.node("SunoListen", (440, 480), {"song": 1}, (360, 260))
    for n in (a, t, q):
        w.link(lib, "clip_id", n, "clip_id")
    w.dump(ROOT / "examples" / "suno" / "08-analyze.json")


def more_audio():
    w = WF()
    snd = w.node("SunoSounds", (0, 0), {"description": "dusty boom bap drum loop", "loop": True, "tempo": 90,
                                        "dry_run": True}, (380, 300))
    sp = w.node("SunoSpeech", (0, 400), {"text": "Welcome to the late show. Here are three new songs.",
                                         "style": "calm late-night radio host", "dry_run": True}, (380, 460))
    a = w.node("SunoLoadAudio", (440, 0), {"song": 1}, (340, 220))
    b = w.node("SunoLoadAudio", (440, 400), {"song": 1}, (340, 220))
    w.link(snd, "clip_ids", a, "clip_id")
    w.link(sp, "clip_ids", b, "clip_id")
    w.dump(ROOT / "examples" / "suno" / "09-sounds-speech.json")


def midi_song():
    w = WF()
    up = w.node("SunoMIDIUpload", (0, 0), {"midi_path": "my-melody.mid"}, (360, 120))
    gen = w.node("SunoGenerateSimple", (420, 0), {"description": "A synthwave track that plays my melody",
                                                  "dry_run": True}, (380, 420))
    a = w.node("SunoLoadAudio", (860, 0), {"song": 1}, (340, 220))
    w.link(up, "midi_upload_id", gen, "midi_upload_id")
    w.link(gen, "clip_ids", a, "clip_id")
    w.dump(ROOT / "examples" / "suno" / "10-midi-song.json")


def mozart_lyrics_song():
    w = WF()
    key = w.node("MozartApiKey", (0, 0), {}, (340, 160))
    lyr = w.node("MozartLyrics", (0, 220), {"prompt": "A hopeful song about the first warm day of spring"}, (380, 260))
    w.link(key, "has_key", lyr, "has_key")
    gen = w.node("MozartGenerate", (440, 0), {
        "prompt": "Bright indie folk, acoustic guitar, hand claps, warm female vocal"}, (400, 520))
    w.link(key, "has_key", gen, "has_key")
    w.link(lyr, "lyrics", gen, "lyrics")
    w.link(lyr, "title", gen, "title")
    a = w.node("MozartLoadAudio", (900, 0), {"song": 1}, (340, 220))
    art = w.node("MozartCoverArt", (900, 280), {"song": 1, "mode": "load current"}, (340, 260))
    prev = w.node("PreviewImage", (1300, 280), {}, (300, 300)) if "PreviewImage" in M else None
    w.link(gen, "song_ids", a, "song_id")
    w.link(gen, "song_ids", art, "song_id")
    if prev:
        w.link(art, "image", prev, "images")
    w.dump(ROOT / "examples" / "mozart" / "03-lyrics-to-song.json")


def mozart_library():
    w = WF()
    key = w.node("MozartApiKey", (0, 0), {}, (340, 160))
    lib = w.node("MozartLibrary", (0, 220), {"source": "api"}, (380, 300))
    w.link(key, "has_key", lib, "has_key")
    info = w.node("MozartSongInfo", (440, 0), {}, (360, 240))
    a = w.node("MozartLoadAudio", (440, 300), {"format": "wav"}, (340, 220))
    lim = w.node("MozartLimits", (0, 560), {}, (380, 260))
    w.link(key, "has_key", lim, "has_key")
    w.link(lib, "song_id", info, "song_id")
    w.link(lib, "song_id", a, "song_id")
    w.dump(ROOT / "examples" / "mozart" / "04-library.json")


def mozart_upload():
    w = WF()
    key = w.node("MozartApiKey", (0, 0), {}, (340, 160))
    upc = w.node("MozartUpload", (0, 220), {"purpose": "cover", "file_path": "my_song.mp3"}, (380, 220))
    upm = w.node("MozartUpload", (0, 480), {"purpose": "midi", "file_path": "my_song.mp3"}, (380, 220))
    w.link(key, "has_key", upc, "has_key")
    w.link(key, "has_key", upm, "has_key")
    cov = w.node("MozartCover", (440, 0), {
        "prompt": "Lo-fi hip hop, dusty drums, warm Rhodes", "instrumental": True, "dry_run": True}, (400, 460))
    w.link(upc, "source_id", cov, "song_id")
    w.link(key, "has_key", cov, "has_key")
    a = w.node("MozartLoadAudio", (900, 0), {"song": 1}, (340, 220))
    w.link(cov, "song_ids", a, "song_id")
    mid = w.node("MozartMidi", (440, 520), {"dry_run": True}, (340, 240))
    w.link(upm, "source_id", mid, "song_id")
    w.link(key, "has_key", mid, "has_key")
    w.dump(ROOT / "examples" / "mozart" / "05-upload-cover-midi.json")


def mozart_loop():
    w = WF()
    key = w.node("MozartApiKey", (0, 0), {}, (340, 160))
    loop = w.node("MozartInstrumentLoop", (0, 220), {
        "instrument": "drums", "bars": "8", "bpm": 124, "key": "A", "key_mode": "minor",
        "prompt": "Tight minimal techno groove, punchy kick, crisp hats", "dry_run": True}, (400, 420))
    w.link(key, "has_key", loop, "has_key")
    a = w.node("MozartLoadAudio", (460, 0), {"song": 1, "format": "wav"}, (340, 220))
    b = w.node("MozartLoadAudio", (460, 280), {"song": 2, "format": "wav"}, (340, 220))
    w.link(loop, "song_ids", a, "song_id")
    w.link(loop, "song_ids", b, "song_id")
    w.dump(ROOT / "examples" / "mozart" / "06-loop.json")


def mozart_mcp():
    w = WF()
    sign = w.node("MozartMCPSignIn", (0, 0), {"action": "sign in"}, (340, 200))
    gen = w.node("MozartMCPGenerate", (0, 260), {
        "prompt": "Warm indie folk song about a long train ride, acoustic guitar, soft harmonies",
        "vocal_gender": "female", "prompt_strength": 0.7, "creative_variation": 0.3,
        "dry_run": True}, (400, 520))
    w.link(sign, "signed_in", gen, "signed_in")
    a = w.node("MozartMCPLoadAudio", (460, 0), {"format": "mp3", "song": 1}, (340, 220))
    b = w.node("MozartMCPLoadAudio", (460, 280), {"format": "mp3", "song": 2}, (340, 220))
    w.link(gen, "song_ids", a, "song_id")
    w.link(gen, "song_ids", b, "song_id")
    w.dump(ROOT / "examples" / "mozart" / "07-mcp-song.json")


def stems_to_ableton():
    """Suno song -> free local stems (ComfyUI-Roformer pack) -> Ableton Live Set."""
    w = WF()
    gen = w.node("SunoGenerateSimple", (0, 0), {
        "description": "An upbeat synthwave song about driving through a neon city at night"}, (380, 320))
    a = w.node("SunoLoadAudio", (440, 0), {"format": "wav", "song": 1}, (340, 220))
    an = w.node("SunoAnalyze", (440, 280), {"song": 1}, (340, 200))
    lo = w.foreign("RoformerLoader", (840, 0), [], [("model", "ROFORMER_MODEL"), ("stems", "STRING")],
                   ["sw-6stem", "cuda", "float32"], (320, 130))
    sep = w.foreign("RoformerSeparate", (840, 190), [("model", "ROFORMER_MODEL"), ("audio", "AUDIO")],
                    [("stems", "ROFORMER_STEMS"), ("target", "AUDIO"), ("other", "AUDIO"), ("info_json", "STRING")],
                    [0, False], (320, 150))
    ab = w.node("SongForgeSendToAbleton", (1220, 0), {}, (380, 480))
    w.link(gen, "clip_ids", a, "clip_id")
    w.link(gen, "clip_ids", an, "clip_id")
    w.link(lo, "model", sep, "model")
    w.link(a, "audio", sep, "audio")
    w.link(sep, "stems", ab, "stems")
    w.link(a, "audio", ab, "mix")
    w.link(a, "title", ab, "title")
    w.link(an, "bpm", ab, "bpm")
    w.link(an, "key", ab, "key")
    w.dump(ROOT / "examples" / "suno" / "11-stems-to-ableton.json")


if __name__ == "__main__":
    simple()
    custom()
    builders()
    extend()
    stems()
    mozart_song()
    mozart_stems()
    library()
    upload_cover()
    analyze()
    more_audio()
    midi_song()
    mozart_lyrics_song()
    mozart_library()
    mozart_upload()
    mozart_loop()
    mozart_mcp()
    stems_to_ableton()
    print("ok")
