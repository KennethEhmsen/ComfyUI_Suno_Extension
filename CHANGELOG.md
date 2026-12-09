# Changelog

All notable changes to SongForge. Versions follow `version` in `pyproject.toml`.

## Unreleased

- **Send to Ableton** node (SongForge → DAW): saves stems as WAVs in an Ableton project folder and writes a Live Set with one track per stem at bar 1, tempo set (detected when `bpm` is 0), the full mix as a muted reference track, and opens it in Live. Takes the stems of the ComfyUI-Roformer splitter directly, so stems cost no credits. Built from your own Live 11/12 default set.
- Example `suno-11-stems-to-ableton.json`.
- Send to Ableton checks free space first (a long song is about 0.7 GB of WAVs), removes a half-written project, and has an `output_folder` input for another drive.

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
