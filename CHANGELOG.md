# Changelog

All notable changes to SongForge. Versions follow `version` in `pyproject.toml`.

## 0.5.0

- SongForge app (`app/`): a local web app for Suno and Mozart outside ComfyUI. FastAPI backend reusing the pack's clients and nodes, Vite + React page with Create, Library, Studio (extend, cover, stems), Accounts and a player. Every paid action shows its price first; a per-action credit limit and fixed take numbers keep retries free. Start with `app/start.bat`. Stems in Studio show a waveform (click to play from that point) and whether each stem is already saved in your SongForge folder, with a save button. New Suno songs play after a one-time unlock that uses one download credit; the app asks first.
- 15 App Mode apps (`example_workflows/*-app-*.json`): Suno sign-in, quick song, custom song, genre recipe, library, extend, cover and stems; Mozart API key, song, library, cover, stems, instrument loop and plan-credit song. They open as a form with a Run button. Paid apps start with `dry_run` on. Built by `tools/make_apps.py`, pictures by `tools/make_app_thumbnails.py`.
- Lyrics guard: some other node packs overwrite every `lyrics` widget with their own placeholder (`custom`) when a workflow loads; SongForge nodes now put your lyrics back.

## 0.4.1

- Pack icon and banner for the Comfy Registry and the README.
- Publish workflow: removed the `skip_checkout` setting the publish action no longer accepts.

## 0.4.0 (2026-12-08)

The first version meant for the Comfy Registry, as `songforge-nodes` with the display name SongForge.

### Suno (official MCP server, OAuth sign-in)

- Sign-in from the **Extensions → Suno** menu, or with the Suno Sign In node. Tokens refresh automatically.
- Generate in Simple and Custom mode, Wait and Load Audio (free stream file first, asks before using a download credit).
- Prompt helpers from a Suno lyrics and styles reference guide: Genre Recipe (19 recipes), Lyrics Section, Style Builder with presets and languages, Exclude Helper and Prompt Check.
- Extend, Full Song (join), Cover, Stems (`two` and `twelve`) and Pick Stem.
- Sounds, Speech, Mashup, Remix / Replace Section, MIDI and MIDI Upload.
- Library, Song Info, Upload Audio, Voice and Custom Model.
- Free analysis: Analyze (BPM, key, beats, sections, tags), Lyric Timing (SRT and LRC) and Listen.
- Credit safety: fixed `run_number` with idempotency keys, retries with the same key, `dry_run` with estimated prices, model check, plain refusal messages, `duration_strict` and `duration_guidance`.

### MozartAI

- REST API with an API key: API Key, Account, Generate, Wait, Load Audio, Cover, Edit Section, Stems, Load Stem, MIDI, Instrument Loop, Master (with three guards), Lyrics, Song Info, Library, Cover Art, Upload and Limits.
- MCP with account sign-in and plan credits: Sign In, MCP Generate (vocal gender and strength sliders), MCP Load Audio and MCP Tool.
- Spend guard `max_credits`, limit-aware retries, plain error hints, cancellable waits.

### Other

- Example workflows moved to `example_workflows/` (named `suno-01-simple-song.json` and so on) with a picture each, so ComfyUI's template browser lists them under songforge-nodes.
- Full documentation in `docs/`: getting started, Suno sign-in, Mozart setup, credits and cost safety, example workflows, prompt helpers, troubleshooting, FAQ and privacy.
- Node reference for all 53 nodes, generated from the code by `tools/make_node_docs.py`; a test keeps it in sync.
- Screenshots of the example workflows in the README.
- Example workflows: nodes no longer overlap in `suno/02`, `suno/03` and `suno/09`.
- Tests run again when the folder is named `songforge-nodes` (the hyphen broke pytest's import of the pack's `__init__.py`).
- Suno Library leaves out stem clips by default (`skip_stems`), so `pick` lands on whole songs.
- Suno Lyric Timing joins Suno's sub-word tokens into words; Analyze shows tags like `singing 99%`. An 'unavailable' answer from either no longer stops the workflow.
- 17 example workflows in `example_workflows/`, generated from the node code.
- CI on Windows and Linux; the Registry publish workflow is manual only.

## Planned

- Ace Data Cloud backend.
- Suno visuals and music video, workspaces and playlists.
