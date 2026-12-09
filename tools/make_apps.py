"""Build the App Mode workflows (run: python tools/make_apps.py).

Each one is a normal workflow plus ComfyUI's App Mode settings in ``extra``:
``linearMode: true`` opens it as an app, and ``linearData`` lists the widgets shown as the
app's form (``[node_id, widget_name, {description}]``) and the nodes whose results it shows.
Files go to example_workflows/<backend>-app-NN-<name>.json, so the template browser lists them.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from make_examples import WF  # noqa: E402

RUN = "Same number = same songs again for free. Change it for new songs."
DRY = "On: only shows the price, nothing is created. Turn off to really create (spends credits)."


class App(WF):
    def __init__(self):
        super().__init__()
        self.inputs, self.outputs = [], []

    def ask(self, nid, widget, description=""):
        """Show a widget in the app's form."""
        node = self.nodes[nid - 1]
        if not any(i["name"] == widget and "widget" in i for i in node["inputs"]):
            raise ValueError(f"{node['type']} has no widget {widget}")
        self.inputs.append([nid, widget, {"description": description}] if description else [nid, widget])

    def show(self, *nids):
        """Show these nodes' results (players, text) in the app."""
        self.outputs += list(nids)

    def dump(self, path):
        super().dump(path)
        import json
        out = ROOT / "example_workflows" / f"{path.parent.name}-{path.name}"
        data = json.loads(out.read_text(encoding="utf-8"))
        data["extra"]["linearMode"] = True
        data["extra"]["linearData"] = {"inputs": self.inputs, "outputs": self.outputs}
        out.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


SUNO = ROOT / "apps" / "suno"
MOZART = ROOT / "apps" / "mozart"


def two_players(w, src, out_name, node_type, in_name, x=460, extra=None):
    a = w.node(node_type, (x, 0), {"song": 1, **(extra or {})}, (340, 220))
    b = w.node(node_type, (x, 280), {"song": 2, **(extra or {})}, (340, 220))
    w.link(src, out_name, a, in_name)
    w.link(src, out_name, b, in_name)
    return a, b


# ---------------------------------------------------------------- Suno

def suno_account():
    w = App()
    s = w.node("SunoSignIn", (0, 0), {}, (340, 220))
    acc = w.node("SunoAccount", (400, 0), {}, (340, 200))
    w.ask(s, "action", "sign in opens suno.com in your browser. Run once; after that it stays signed in.")
    w.ask(s, "pasted_callback_url", "Only if the browser page didn't come back: paste its address here.")
    w.ask(acc, "refresh", "Change to read your credits again.")
    w.show(s, acc)
    w.dump(SUNO / "app-01-sign-in.json")


def suno_quick():
    w = App()
    gen = w.node("SunoGenerateSimple", (0, 0), {
        "description": "An upbeat synthwave song about driving through a neon city at night",
        "dry_run": True}, (380, 320))
    a, b = two_players(w, gen, "clip_ids", "SunoLoadAudio", "clip_id")
    w.ask(gen, "description", "Describe the song: genre, mood, instruments, what it's about.")
    w.ask(gen, "instrumental", "On = no vocals.")
    w.ask(gen, "title", "Optional. Empty = Suno picks one.")
    w.ask(gen, "duration_seconds", "0 = Suno decides. 15-360 seconds otherwise.")
    w.ask(gen, "run_number", RUN)
    w.ask(gen, "dry_run", DRY)
    w.show(gen, a, b)
    w.dump(SUNO / "app-02-quick-song.json")


def suno_custom():
    w = App()
    gen = w.node("SunoGenerateCustom", (0, 0), {
        "lyrics": "[Verse 1]\nCity lights are calling out my name\n\n[Chorus]\nWe drive until the morning\n",
        "style": "synthwave, gated drums, warm analog bass, female vocals, 110 bpm",
        "title": "Neon Drive", "dry_run": True}, (400, 560))
    a, b = two_players(w, gen, "clip_ids", "SunoLoadAudio", "clip_id")
    w.ask(gen, "lyrics", "Your lyrics. Use [Verse], [Chorus], [Bridge] tags for sections.")
    w.ask(gen, "style", "Genre, tempo, instruments, voice. Up to 1000 characters.")
    w.ask(gen, "title")
    w.ask(gen, "exclude", "Things to keep out, for example: trap hi-hats, autotune.")
    w.ask(gen, "instrumental", "On = no vocals (lyrics are ignored).")
    w.ask(gen, "vocal_gender")
    w.ask(gen, "duration_seconds", "0 = Suno decides. 15-360 seconds otherwise.")
    w.ask(gen, "run_number", RUN)
    w.ask(gen, "dry_run", DRY)
    w.show(gen, a, b)
    w.dump(SUNO / "app-03-custom-song.json")


def suno_recipe():
    w = App()
    rec = w.node("SunoGenreRecipe", (0, 0), {"recipe": "Hypnotic trance - Subharmonic Orbit"}, (340, 140))
    gen = w.node("SunoGenerateCustom", (400, 0), {"dry_run": True}, (400, 560))
    for out, inp in (("lyrics", "lyrics"), ("style", "style"), ("title", "title"), ("exclude", "exclude")):
        w.link(rec, out, gen, inp)
    a, b = two_players(w, gen, "clip_ids", "SunoLoadAudio", "clip_id", x=860)
    w.ask(rec, "recipe", "A ready genre recipe from the SUNO style guide: lyrics, style and title in one pick.")
    w.ask(gen, "vocal_gender")
    w.ask(gen, "run_number", RUN)
    w.ask(gen, "dry_run", DRY)
    w.show(gen, a, b)
    w.dump(SUNO / "app-04-genre-recipe.json")


def suno_library():
    w = App()
    lib = w.node("SunoLibrary", (0, 0), {"source": "my songs", "limit": 10, "pick": 1}, (380, 360))
    info = w.node("SunoSongInfo", (440, 0), {"song": 1}, (340, 200))
    a = w.node("SunoLoadAudio", (440, 260), {"song": 1}, (340, 220))
    w.link(lib, "clip_id", info, "clip_id")
    w.link(lib, "clip_id", a, "clip_id")
    w.ask(lib, "source", "my songs = newest first, or search by title/style.")
    w.ask(lib, "query", "Only for search.")
    w.ask(lib, "limit", "How many songs to list.")
    w.ask(lib, "pick", "Which song in the list to play (1 = first).")
    w.ask(lib, "refresh", "Change to read the library again.")
    w.show(lib, info, a)
    w.dump(SUNO / "app-05-library.json")


def _library_source(w, x=0):
    lib = w.node("SunoLibrary", (x, 0), {"source": "my songs", "limit": 10, "pick": 1}, (380, 360))
    w.ask(lib, "source", "Where to find the song to work on.")
    w.ask(lib, "query", "Only for search.")
    w.ask(lib, "pick", "Which song in the list (1 = newest). The list shows below.")
    return lib


def suno_extend():
    w = App()
    lib = _library_source(w)
    ext = w.node("SunoExtend", (440, 0), {"song": 1, "dry_run": True}, (380, 520))
    full = w.node("SunoFullSong", (880, 0), {"song": 1}, (300, 120))
    a = w.node("SunoLoadAudio", (1240, 0), {"song": 1}, (340, 220))
    w.link(lib, "clip_id", ext, "clip_id")
    w.link(ext, "clip_ids", full, "clip_id")
    w.link(full, "clip_id", a, "clip_id")
    w.ask(ext, "lyrics", "Lyrics for the new part. Empty = instrumental continuation.")
    w.ask(ext, "style", "Style for the new part. Empty = keep the song's style.")
    w.ask(ext, "continue_at", "Seconds into the song to continue from. 0 = from the end.")
    w.ask(ext, "run_number", RUN)
    w.ask(ext, "dry_run", DRY)
    w.show(lib, ext, a)
    w.dump(SUNO / "app-06-extend.json")


def suno_cover():
    w = App()
    lib = _library_source(w)
    cov = w.node("SunoCover", (440, 0), {"song": 1, "style": "acoustic folk, warm upright bass, brushed snare",
                                         "dry_run": True}, (400, 560))
    w.link(lib, "clip_id", cov, "clip_id")
    a, b = two_players(w, cov, "clip_ids", "SunoLoadAudio", "clip_id", x=900)
    w.ask(cov, "style", "The new style or genre.")
    w.ask(cov, "lyrics", "Lyrics to sing. Empty = instrumental cover.")
    w.ask(cov, "title")
    w.ask(cov, "run_number", RUN)
    w.ask(cov, "dry_run", DRY)
    w.show(lib, cov, a, b)
    w.dump(SUNO / "app-07-cover.json")


def suno_stems():
    w = App()
    lib = _library_source(w)
    st = w.node("SunoStems", (440, 0), {"song": 1, "mode": "two", "dry_run": True}, (360, 260))
    pv = w.node("SunoPickStem", (860, 0), {"part": "vocals", "take": 1}, (300, 130))
    pi = w.node("SunoPickStem", (860, 200), {"part": "instrumental", "take": 1}, (300, 130))
    a = w.node("SunoLoadAudio", (1220, 0), {"song": 1}, (340, 220))
    b = w.node("SunoLoadAudio", (1220, 280), {"song": 1}, (340, 220))
    w.link(lib, "clip_id", st, "clip_id")
    w.link(st, "stems_json", pv, "stems_json")
    w.link(st, "stems_json", pi, "stems_json")
    w.link(pv, "clip_id", a, "clip_id")
    w.link(pi, "clip_id", b, "clip_id")
    w.ask(st, "mode", "two = vocals + instrumental (about 10 credits). twelve = 12 parts (about 50).")
    w.ask(st, "run_number", RUN)
    w.ask(st, "dry_run", DRY)
    w.show(lib, st, a, b)
    w.dump(SUNO / "app-08-stems.json")


# -------------------------------------------------------------- Mozart

def mozart_account():
    w = App()
    key = w.node("MozartApiKey", (0, 0), {}, (340, 160))
    acc = w.node("MozartAccount", (400, 0), {}, (340, 200))
    w.link(key, "has_key", acc, "has_key")
    w.ask(key, "api_key", "Paste your key from mozartai.com once and Run. It is saved, and this box is cleared.")
    w.ask(key, "action")
    w.ask(acc, "refresh", "Change to read your credits again.")
    w.show(key, acc)
    w.dump(MOZART / "app-01-api-key.json")


def mozart_song():
    w = App()
    key = w.node("MozartApiKey", (0, 0), {}, (340, 160))
    gen = w.node("MozartGenerate", (400, 0), {
        "prompt": "An upbeat synthwave song about driving through a neon city at night, "
                  "gated drums, warm analog bass, female vocals", "dry_run": True, "max_credits": 50}, (400, 460))
    w.link(key, "has_key", gen, "has_key")
    a, b = two_players(w, gen, "song_ids", "MozartLoadAudio", "song_id", x=860)
    w.ask(gen, "prompt", "Describe the song: genre, mood, instruments, voice.")
    w.ask(gen, "lyrics", "Optional. Empty = Mozart writes them (or none if instrumental).")
    w.ask(gen, "title")
    w.ask(gen, "instrumental", "On = no vocals.")
    w.ask(gen, "duration_seconds", "0 = Mozart decides.")
    w.ask(gen, "run_number", RUN)
    w.ask(gen, "max_credits", "Refuse anything that costs more than this. 0 = no limit.")
    w.ask(gen, "dry_run", DRY)
    w.show(gen, a, b)
    w.dump(MOZART / "app-02-song.json")


def mozart_library():
    w = App()
    key = w.node("MozartApiKey", (0, 0), {}, (340, 160))
    lib = w.node("MozartLibrary", (0, 220), {"source": "any"}, (380, 300))
    w.link(key, "has_key", lib, "has_key")
    info = w.node("MozartSongInfo", (440, 0), {}, (360, 240))
    a = w.node("MozartLoadAudio", (440, 300), {"format": "mp3"}, (340, 220))
    w.link(lib, "song_id", info, "song_id")
    w.link(lib, "song_id", a, "song_id")
    w.ask(lib, "count", "How many songs to list.")
    w.ask(lib, "pick", "Which song in the list to play (1 = newest).")
    w.ask(lib, "source")
    w.ask(a, "format", "mp3 or wav (44.1 kHz).")
    w.ask(lib, "refresh", "Change to read the library again.")
    w.show(lib, info, a)
    w.dump(MOZART / "app-03-library.json")


def _mozart_source(w):
    key = w.node("MozartApiKey", (0, 0), {}, (340, 160))
    lib = w.node("MozartLibrary", (0, 220), {"source": "any"}, (380, 300))
    w.link(key, "has_key", lib, "has_key")
    w.ask(lib, "pick", "Which song in the list (1 = newest). The list shows below.")
    w.ask(lib, "source")
    return key, lib


def mozart_cover():
    w = App()
    key, lib = _mozart_source(w)
    cov = w.node("MozartCover", (440, 0), {"prompt": "Lo-fi hip hop, dusty drums, warm Rhodes",
                                           "dry_run": True, "max_credits": 50}, (400, 460))
    w.link(lib, "song_id", cov, "song_id")
    w.link(key, "has_key", cov, "has_key")
    a, b = two_players(w, cov, "song_ids", "MozartLoadAudio", "song_id", x=900)
    w.ask(cov, "prompt", "The cover's new style.")
    w.ask(cov, "lyrics", "Optional new lyrics.")
    w.ask(cov, "instrumental")
    w.ask(cov, "title")
    w.ask(cov, "run_number", RUN)
    w.ask(cov, "max_credits", "Refuse anything that costs more than this. 0 = no limit.")
    w.ask(cov, "dry_run", DRY)
    w.show(lib, cov, a, b)
    w.dump(MOZART / "app-04-cover.json")


def mozart_stems():
    w = App()
    key, lib = _mozart_source(w)
    st = w.node("MozartStems", (440, 0), {"song": 1, "mode": "twoStem", "dry_run": True}, (360, 240))
    v = w.node("MozartLoadStem", (860, 0), {"label": "vocals"}, (320, 160))
    i = w.node("MozartLoadStem", (860, 220), {"label": "instrumental"}, (320, 160))
    w.link(lib, "song_id", st, "song_id")
    w.link(key, "has_key", st, "has_key")
    w.link(st, "stems_json", v, "stems_json")
    w.link(st, "stems_json", i, "stems_json")
    w.ask(st, "mode", "twoStem = vocals + instrumental. fourStem = up to nine instruments.")
    w.ask(st, "run_number", RUN)
    w.ask(st, "max_credits", "Refuse anything that costs more than this. 0 = no limit.")
    w.ask(st, "dry_run", DRY)
    w.show(lib, st, v, i)
    w.dump(MOZART / "app-05-stems.json")


def mozart_loop():
    w = App()
    key = w.node("MozartApiKey", (0, 0), {}, (340, 160))
    loop = w.node("MozartInstrumentLoop", (0, 220), {
        "instrument": "drums", "bars": "8", "bpm": 124, "key": "A", "key_mode": "minor",
        "prompt": "Tight minimal techno groove, punchy kick, crisp hats", "dry_run": True}, (400, 420))
    w.link(key, "has_key", loop, "has_key")
    a, b = two_players(w, loop, "song_ids", "MozartLoadAudio", "song_id", extra={"format": "wav"})
    for name, desc in (("instrument", ""), ("prompt", "Describe the groove or sound."), ("bpm", ""),
                       ("key", ""), ("key_mode", ""), ("bars", ""), ("run_number", RUN),
                       ("max_credits", "Refuse anything that costs more than this."), ("dry_run", DRY)):
        w.ask(loop, name, desc)
    w.show(loop, a, b)
    w.dump(MOZART / "app-06-instrument-loop.json")


def mozart_mcp():
    w = App()
    sign = w.node("MozartMCPSignIn", (0, 0), {"action": "sign in"}, (340, 200))
    gen = w.node("MozartMCPGenerate", (0, 260), {
        "prompt": "Warm indie folk song about a long train ride, acoustic guitar, soft harmonies",
        "dry_run": True}, (400, 520))
    w.link(sign, "signed_in", gen, "signed_in")
    a, b = two_players(w, gen, "song_ids", "MozartMCPLoadAudio", "song_id", extra={"format": "mp3"})
    w.ask(gen, "prompt", "Describe the song: genre, mood, instruments.")
    w.ask(gen, "lyrics", "Optional.")
    w.ask(gen, "title")
    w.ask(gen, "instrumental")
    w.ask(gen, "vocal_gender")
    w.ask(gen, "prompt_strength", "-1 = default. Higher follows the prompt more closely.")
    w.ask(gen, "creative_variation", "-1 = default. Higher = more surprising.")
    w.ask(gen, "run_number", RUN)
    w.ask(gen, "dry_run", "On: only shows the price. Turn off to really create (uses your Mozart plan credits).")
    w.show(sign, gen, a, b)
    w.dump(MOZART / "app-07-plan-song.json")


ALL = (suno_account, suno_quick, suno_custom, suno_recipe, suno_library, suno_extend, suno_cover, suno_stems,
       mozart_account, mozart_song, mozart_library, mozart_cover, mozart_stems, mozart_loop, mozart_mcp)

if __name__ == "__main__":
    for f in ALL:
        f()
    print(f"ok, {len(ALL)} apps")
