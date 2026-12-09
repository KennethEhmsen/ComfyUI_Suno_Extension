# SongForge

![SongForge: AI music nodes for ComfyUI, Suno and Mozart](https://raw.githubusercontent.com/KennethEhmsen/songforge-nodes/main/assets/banner.png)

**AI music nodes for ComfyUI.** Make songs, covers, extensions, stems, sound effects, speech and MIDI with **Suno** and **MozartAI**, right inside your ComfyUI workflows, with your own accounts.

![Suno Generate (Simple) and two Load Audio nodes in ComfyUI](https://raw.githubusercontent.com/KennethEhmsen/songforge-nodes/main/docs/images/suno-01-simple-song.png)

- **Suno** through Suno's **official MCP server**. Sign in once with your suno.com account in the browser. No API key, and the sign-in refreshes itself.
- **MozartAI** (model Hans 2) through its REST API with an API key, or through its MCP server with your Mozart account.
- **53 nodes**: generate, custom lyrics and style, extend, cover, stems, mashup, remix, sounds, speech, MIDI, uploads, your library, voices, custom models, free analysis (BPM, key, beats, lyric timing) and prompt helpers.
- **Built not to waste credits**: a dry run shows the price first, a fixed `run_number` makes re-runs free instead of paying twice, retries never charge twice, and Mozart nodes have a `max_credits` ceiling.
- Songs come out as ComfyUI `AUDIO`, so they work with Preview Audio, Save Audio and any other audio nodes.

> **Status:** version 0.4.0, on the [Comfy Registry](https://registry.comfy.org/nodes/songforge-nodes) as `songforge-nodes`. An Ace Data Cloud backend is planned for a later release.

## Install

**ComfyUI Manager**: open **Manager → Custom Nodes Manager**, search for **SongForge**, install, and restart ComfyUI. Or with comfy-cli: `comfy node install songforge-nodes`.

**git**, in ComfyUI's `custom_nodes` folder:

```bash
git clone https://github.com/KennethEhmsen/songforge-nodes.git
cd songforge-nodes
python -m pip install -r requirements.txt
```

Use the Python that runs ComfyUI. For the Windows portable build that's `..\..\..\python_embeded\python.exe -m pip install -r requirements.txt`. Then close ComfyUI completely and start it again (the Restart button doesn't always reload Python).

More detail: [Getting started](docs/getting-started.md).

## Quick start

**Suno**

1. Choose **Extensions → Suno → Suno: Sign in** and approve in the browser tab that opens.
2. Open the **suno-01-simple-song** template (**Templates** in the left sidebar → songforge-nodes, or the file `example_workflows/suno-01-simple-song.json`), write a description, and queue. That's about 10 credits for two songs, saved to `ComfyUI/output/suno/`.

**Mozart**

1. Add **Mozart API Key**, paste your key from <https://mozartai.com/developers/account>, and queue once. The key is saved and the box empties itself.
2. Open `example_workflows/mozart-01-song.json`, write a prompt, and queue. That's 25 credits for two songs, saved to `ComfyUI/output/mozart/`.

No API credits, but a Mozart Creator plan? Use the **Mozart Sign In (MCP)** nodes instead: [Mozart setup](docs/mozart-setup.md).

Want to see the price first? Turn on `dry_run`. Want new songs instead of the same ones? Change `run_number`.

## What's in the box

| | Suno | Mozart |
| --- | --- | --- |
| Connect | Sign In (OAuth), Account, List MCP Tools | API Key, Account, Limits; Sign In (MCP) |
| Make songs | Generate (Simple), Generate (Custom) | Generate, MCP Generate |
| Change songs | Extend, Full Song, Cover, Mashup, Remix / Replace Section | Cover, Edit Section, Master |
| Split and convert | Stems, Pick Stem, MIDI, MIDI Upload | Stems, Load Stem, MIDI, Instrument Loop |
| More audio | Sounds, Speech | |
| Your songs | Library, Song Info, Upload Audio, Voice, Custom Model | Library, Song Info, Upload, Cover Art, Lyrics |
| Get the audio | Wait, Load Audio | Wait, Load Audio, MCP Load Audio |
| Free analysis | Analyze, Lyric Timing, Listen | |
| Prompt helpers | Genre Recipe, Lyrics Section, Style Builder, Exclude Helper, Prompt Check | (the Suno helpers work for Mozart too) |

Every node, with all its inputs and outputs: [Suno node reference](docs/nodes/suno.md) · [Mozart node reference](docs/nodes/mozart.md).

![Genre Recipe and Prompt Check feeding Suno Generate (Custom)](https://raw.githubusercontent.com/KennethEhmsen/songforge-nodes/main/docs/images/suno-02-custom-recipe.png)

## Apps

15 ready apps for ComfyUI's **App Mode**: a simple form with a **Run** button and players for the results, no node graph to wire. Open one from the template browser (**songforge-nodes**, the `*-app-*` entries) and it starts as an app. Suno: sign in, quick song, custom song, genre recipe, library, extend, cover and stems. Mozart: API key, song, library, cover, stems, instrument loop and plan-credit song. Every paid app starts with `dry_run` on, so the first Run only shows the price. See [Apps](docs/apps.md).

![The Custom Song app](https://raw.githubusercontent.com/KennethEhmsen/songforge-nodes/main/example_workflows/suno-app-03-custom-song.jpg)

## SongForge app (outside ComfyUI)

A local web app for Suno and Mozart in [`app/`](app): create, library, studio (extend, cover, stems) and a player, with the same credit safety. On Windows, double-click `app/start.bat`. See [the app's README](app/README.md).

![The SongForge app](https://raw.githubusercontent.com/KennethEhmsen/songforge-nodes/main/docs/images/app-create.jpg)

## Example workflows

17 small workflows in [`example_workflows`](example_workflows), also listed in ComfyUI's template browser under **songforge-nodes**: simple and custom songs, extend, stems, your library, upload and cover, analysis, sounds and speech, MIDI, instrument loops and Mozart MCP. Many start with `dry_run` on, so opening them spends nothing. See [Example workflows](docs/examples.md) for what each one does and costs.

![Suno Stems split into vocals and instrumental](https://raw.githubusercontent.com/KennethEhmsen/songforge-nodes/main/docs/images/suno-05-stems.png)

## Credits and safety

Suno and Mozart charge when a job starts, even if something fails later. SongForge protects you:

- **`dry_run`** shows the price and your balance, creates nothing, and skips the nodes after it.
- **`run_number` is fixed by default.** The same inputs and number replay the first result for free for 24 hours, so a re-run, a crash or a network error never charges twice. Change the number for something new.
- **Retries use the same idempotency key**, so they can't charge twice.
- **`max_credits`** on Mozart nodes stops a job that costs more than you allow. Mozart Master also needs you to type the price to confirm.

Read [Credits and cost safety](docs/credits-and-safety.md) for prices and which plans a node needs.

## Documentation

- [Getting started](docs/getting-started.md)
- [Suno sign-in](docs/suno-sign-in.md)
- [Mozart setup](docs/mozart-setup.md): API key and MCP sign-in
- [Credits and cost safety](docs/credits-and-safety.md)
- [Apps (App Mode)](docs/apps.md)
- [Example workflows](docs/examples.md)
- [Writing prompts with the helper nodes](docs/prompt-helpers.md)
- [Node reference: Suno](docs/nodes/suno.md) · [Mozart](docs/nodes/mozart.md)
- [Troubleshooting](docs/troubleshooting.md)
- [FAQ](docs/faq.md)
- [Privacy and stored files](docs/privacy.md)
- [Changelog](CHANGELOG.md)

## Privacy

SongForge talks only to Suno and MozartAI. Nothing goes to SongForge's authors, and there is no telemetry. Sign-in tokens and your Mozart key are stored in `ComfyUI/user/suno/`; treat those files like passwords. Details: [Privacy and stored files](docs/privacy.md).

SongForge is an independent project, not made by or affiliated with Suno or MozartAI.

## Development

```bash
python -m pip install -r requirements.txt pytest av numpy pillow
python -m pytest -q
```

The node reference and the example workflows are generated from the node code. After changing a node's inputs, run:

```bash
python tools/make_node_docs.py
python tools/make_examples.py
python tools/make_apps.py
python tools/make_app_thumbnails.py
```

A test fails when `docs/nodes/` is out of date. Publishing to the Comfy Registry is described in [PUBLISHING.md](PUBLISHING.md).

## License

[MIT](LICENSE)
