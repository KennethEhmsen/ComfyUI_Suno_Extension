# Example workflows

SongForge ships 17 ready workflows in `example_workflows/`: 10 for Suno (`suno-*.json`) and 7 for Mozart (`mozart-*.json`). Each is small and shows one idea. Copy the parts you need into your own workflows.

Many examples start with `dry_run` on, so opening and queuing them spends nothing until you turn it off. The cost column says what a real run costs.

## Opening the example workflows

Any of these works:

- **Template browser** (easiest). Click **Templates** in ComfyUI's left sidebar (in some versions **Workflow → Browse Templates**) and pick **songforge-nodes**. Every example is there with a picture of the graph.
- **Drag** the `.json` file from the `example_workflows` folder onto the ComfyUI canvas.
- **Workflow → Open** in ComfyUI's menu and pick the file.
- **Workflows panel.** Copy the files from `example_workflows` into `ComfyUI/user/default/workflows/songforge-nodes/`. They then show up in the Workflows panel (press `W`).

The folder is inside the install: `ComfyUI/custom_nodes/songforge-nodes/example_workflows/`.

## Suno examples

Sign in first (**Extensions → Suno → Suno: Sign in**).

| File | What it shows | Cost |
| --- | --- | --- |
| `suno-01-simple-song.json` | **Generate (Simple)** from a description, then **Load Audio** for both songs. The quickest start. | about 10 |
| `suno-02-custom-recipe.json` | **Genre Recipe** fills lyrics, style, exclude and title for **Generate (Custom)**; **Prompt Check** checks them first. | about 10 |
| `suno-03-custom-builders.json` | A chain of **Lyrics Section** nodes builds the lyrics and **Style Builder** writes the style, then Generate (Custom). | about 10 |
| `suno-04-extend.json` | Generate, **Extend** the first song, **Full Song (join)** puts it together, then Load Audio. | about 20 |
| `suno-05-stems.json` | Generate, **Stems** (`two`), then **Pick Stem** and Load Audio for the vocals and the instrumental. | about 20 |
| `suno-06-library.json` | **Library** picks your newest song, **Song Info** shows its lyrics and cover, Load Audio plays it. | free |
| `suno-07-upload-cover.json` | **Upload Audio** sends `input/my-demo.mp3` to Suno, then **Cover** restyles it. Cover starts with `dry_run` on. | free until you turn dry run off, then about 10 |
| `suno-08-analyze.json` | Library, then **Analyze** (BPM, key, beats, sections), **Lyric Timing** (SRT and LRC) and **Listen** (ask a question about the song). | free |
| `suno-09-sounds-speech.json` | **Sounds** makes a drum loop and **Speech** a radio intro. Both start with `dry_run` on. | free until you turn dry run off |
| `suno-10-midi-song.json` | **MIDI Upload** sends `input/my-melody.mid`, then Generate (Simple) plays that score. Starts with `dry_run` on. | free until you turn dry run off, then about 10 |
| `suno-11-stems-to-ableton.json` | Generate (Simple) → Load Audio (wav) → **Roformer Separate** (free local 6-stem split, needs the ComfyUI-Roformer pack) → **Send to Ableton**, with BPM and key from the free Analyze. Opens a Live Set with one track per stem. | like Generate (Simple); the stems are free |

Files you provide yourself: put `my-demo.mp3` (example 07) and `my-melody.mid` (example 10) in `ComfyUI/input/`, or change `file_path` to your own file.

## Mozart examples

The REST examples (01-06) start with **Mozart API Key**: paste your key once, then leave it empty. Example 07 uses the account sign-in instead. See [Mozart setup](mozart-setup.md).

| File | What it shows | Cost |
| --- | --- | --- |
| `mozart-01-song.json` | API Key and **Account**, then **Generate** and **Load Audio** for both songs. | 25 |
| `mozart-02-stems.json` | Generate, **Stems** (`twoStem`), then **Load Stem** for the vocals and the instrumental. | 25 + about 23 per minute of song |
| `mozart-03-lyrics-to-song.json` | **Lyrics** writes the words and a title, Generate sings them, then Load Audio and **Cover Art**. | 25 (lyrics and cover art are free) |
| `mozart-04-library.json` | **Library** picks your newest song made here, then **Song Info** and Load Audio, plus **Limits**. | free |
| `mozart-05-upload-cover-midi.json` | **Upload** `input/my_song.mp3`, **Cover** it as an instrumental and turn it into **MIDI**. Cover and MIDI start with `dry_run` on. | free until you turn dry run off, then 27 + 16 |
| `mozart-06-loop.json` | **Instrument Loop**: an 8-bar techno drum loop at 124 BPM in A minor, both takes loaded as wav. Starts with `dry_run` on. | free until you turn dry run off, then 33 |
| `mozart-07-mcp-song.json` | **Mozart Sign In (MCP)**, then **MCP Generate** with a female voice and the strength sliders, and **MCP Load Audio** for both songs. Starts with `dry_run` on. | free until you turn dry run off, then plan credits |

For example 05, put `my_song.mp3` in `ComfyUI/input/`, or change `file_path`.

## Mixing backends

The backends share plain text and ComfyUI `AUDIO`, so they connect:

- **Suno prompt helpers → Mozart.** Connect a Style Builder or Genre Recipe `style` to Mozart Generate's `prompt`, and `lyrics` to `lyrics`.
- **Suno song → Mozart.** Suno Load Audio's `audio` into **Mozart Upload**, then Mozart Cover, Edit Section or MIDI.
- **Mozart MIDI → Suno.** The `.mid` from Mozart MIDI into **Suno MIDI Upload**, then Suno Generate (Simple) plays it.
- **Any audio → other node packs.** `AUDIO` outputs work with ComfyUI's Preview Audio and Save Audio, and with audio node packs such as local stem splitters.

## Rebuilding the examples

The example files are generated from the nodes' own inputs by `tools/make_examples.py`, so they always match the current nodes. After changing a node's inputs, run:

```bash
python tools/make_examples.py
```

The template browser shows `<name>.jpg` next to each `<name>.json` as its picture. To redraw them, start ComfyUI with this pack and run `node tools/make_thumbnails.js` (needs Node.js and Playwright).
