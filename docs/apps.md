# Apps (App Mode)

ComfyUI's **App Mode** turns a workflow into a simple page: a form on one side, a **Run** button, and the results (players, prices, song lists) on the other. SongForge ships 15 apps built that way, so you can make songs without touching the node graph.

## Opening an app

- **Template browser.** Click **Templates** in the left sidebar, pick **songforge-nodes**, and choose an entry whose name has `app` in it (for example `suno-app-02-quick-song`). It opens straight into App Mode.
- **Workflows panel.** Copy the `*-app-*.json` files from `custom_nodes/songforge-nodes/example_workflows/` into `ComfyUI/user/default/workflows/songforge-nodes/apps/`. They then show in the Workflows panel (press `W`) and in App Mode's list of apps.
- **See the nodes.** Switch to the node graph with the toggle at the top. Everything the app does is ordinary SongForge nodes, so you can change it and save your own version. In the graph, **App Builder** lets you choose which fields and results the app shows.

App Mode needs a recent ComfyUI frontend (1.41.13 or newer). On an older frontend the files open as normal workflows.

## How the apps keep credits safe

- **Dry run is on when an app opens.** The first Run only shows what it would cost and your balance. Turn **Dry run** off and Run again to really create.
- **Run number.** The same inputs with the same run number give the same songs back without a new charge (within 24 hours). Change the run number to get new songs.
- **Max credits** (Mozart). Anything priced above it is refused before it starts.

## Suno apps

Sign in once with **suno-app-01-sign-in** (or **Extensions → Suno → Sign in**).

| App | What it does | Cost |
| --- | --- | --- |
| `suno-app-01-sign-in` | Sign in to suno.com and show your credits. | free |
| `suno-app-02-quick-song` | Describe a song, get two. | about 10 |
| `suno-app-03-custom-song` | Your lyrics, style, title and exclusions. | about 10 |
| `suno-app-04-genre-recipe` | Pick one of the genre recipes from the style guide; it fills lyrics, style and title. | about 10 |
| `suno-app-05-library` | List or search your songs and play one. | free |
| `suno-app-06-extend` | Pick a song from your library and continue it; plays the joined full song. | about 10 |
| `suno-app-07-cover` | Pick a song and make a cover in a new style. | about 10 |
| `suno-app-08-stems` | Pick a song and split it into vocals and instrumental. | about 10 (`twelve`: about 50) |

## Mozart apps

Save your API key once with **mozart-app-01-api-key**. The plan-credit app signs in with your Mozart account instead.

| App | What it does | Cost |
| --- | --- | --- |
| `mozart-app-01-api-key` | Save your API key and show your credits. | free |
| `mozart-app-02-song` | Prompt, optional lyrics, get two songs. | 25 |
| `mozart-app-03-library` | List your songs and play one as mp3 or wav. | free |
| `mozart-app-04-cover` | Pick a song and cover it in a new style. | about 27 |
| `mozart-app-05-stems` | Pick a song and split it into vocals and instrumental. | about 23 per minute |
| `mozart-app-06-instrument-loop` | An instrument loop by instrument, BPM, key and bars. | 33 |
| `mozart-app-07-plan-song` | A song on your Mozart plan credits (account sign-in). | plan credits |

## Rebuilding the apps

The apps are generated from the node code:

```bash
python tools/make_apps.py            # the workflows, with App Mode settings in extra.linearData
python tools/make_app_thumbnails.py  # the pictures for the template browser
```
