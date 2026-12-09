# SongForge app

Suno and Mozart in your browser, without ComfyUI. Make songs, browse your library, extend, cover and split them into stems, and play or download everything in one place.

![Create](../docs/images/app-create.jpg)

It runs on your own computer (`http://127.0.0.1:8777`) and uses the same code as the SongForge nodes, so the same credit safety applies.

## Start it

**Windows:** double-click `start.bat` in this folder. The first start sets up a small Python environment (needs Python 3.10 or newer), then your browser opens the app.

**macOS / Linux:** run `./start.sh`.

Or by hand, from this folder:

```bash
pip install -r requirements.txt
python -m songforge_app            # --port 8800, --no-browser
```

## First steps

1. Open **Accounts**. Click **Sign in to Suno**: suno.com opens in your browser, and after you approve it comes back to the app by itself. For Mozart, paste your API key (mozartai.com → Developers). You can also sign in with your Mozart account to use your plan credits.
2. Go to **Create**, pick Suno or Mozart, describe a song, and click **Create 2 songs**.
3. The app first shows the price and your balance and asks you to confirm. Nothing is charged before you click **Create** in that box.
4. The songs appear on the right while they are made. Play them as soon as they are ready, download them, or send them to the **Studio** to extend, cover or split them.

## Pages

| Page | What you do there |
| --- | --- |
| **Create** | Suno: Quick (a description), Custom (lyrics, style, title, things to leave out, voice) and Recipes (19 ready songs from the Suno style guide). Mozart: Song, Instrument loop, and Plan credits. |
| **Library** | Your Suno and Mozart songs, with search and liked songs (Suno). |
| **Studio** | Extend (Suno), Cover and Stems for one song. Extend can join the new part into one full song. Stems play right there. |
| **Accounts** | Sign-ins, credits, your limit per action, and where songs are saved. |

The player at the bottom plays any song. Space bar plays and pauses.

## Credit safety

- Every paid action runs a free dry run first and shows the price before you confirm.
- **Limit per action** (Accounts, default 100) refuses anything priced above it before it starts.
- **Take number.** The same inputs with the same take give the same songs back without a new charge (within 24 hours), so a retry after an error never pays twice. After a successful run the take goes up by one, so the next click makes new songs.

## Where things are kept

- Sign-ins and the Mozart key: `~/.songforge` (Windows: `C:\Users\<you>\.songforge`). Set `SONGFORGE_CONFIG_DIR` to use another folder.
- Saved songs (the folder button on a song): `~/Music/SongForge/suno` and `.../mozart`. Set `SONGFORGE_OUTPUT_DIR` to change it.
- The app only answers pages on this computer; requests from other websites are refused.

## Development

```bash
cd web && npm install && npm run dev    # page on :5173, passes /api to :8777
python -m songforge_app --no-browser    # API on :8777 (run from app/)
npm run build                           # writes web/dist, served by the Python app
```

The backend is FastAPI (`songforge_app/`); the page is Vite + React + TypeScript (`web/src/`). Tests: `python -m pytest tests/test_app.py` from the repository root.
