# KonvixKlips

A free app for your own PC that listens to long gaming recordings, finds the best moments, and lines them
up as short vertical clips for TikTok, YouTube Shorts and Instagram Reels.

Everything runs on your PC. Only the *text* of what's said near each moment is sent to Google Gemini to
judge it. Your video and audio never leave your computer.

> **Current stage: 1 of 4** (find moments and review them). Exporting finished clips with subtitles comes in Stage 2.

## Install (first time)

You need these free programs installed once:

1. **Python 3.11 or newer** from [python.org](https://www.python.org/downloads/). During install, tick **"Add python.exe to PATH"**.
2. **Node.js (LTS)** from [nodejs.org](https://nodejs.org/). Only needed to build the screens.
3. **ffmpeg**: download `ffmpeg-release-essentials.zip` from [gyan.dev](https://www.gyan.dev/ffmpeg/builds/),
   open the zip, and copy `ffmpeg.exe` and `ffprobe.exe` from its `bin` folder into `tools\ffmpeg\` in this project.

## Run it

Double-click **`start.bat`** in this folder (or run it from a terminal).

- The first start takes a few minutes while it installs the Python libraries and builds the screens.
- Your browser opens at `http://127.0.0.1:47821`. The app is only reachable from this PC.
- **Keep the black KonvixKlips window open** while you use the app. Close it to quit.
- Running `start.bat` again while it's already running just opens the browser again.

The first scan also downloads the speech model (about 460 MB, once).

## Using it

1. **First run:** a short setup asks for your free Gemini key (it shows you how to get one) and where finished clips should go. You can skip it and come back from the settings panel.
2. **New session:** click **Choose a recording…**, pick the game, tell it which audio track is your mic, Discord, or game sound, and pick how picky it should be. Click **Start scan**.
3. A progress bar shows each step. You can close the browser tab; the scan keeps going. Reopen it from **Your sessions** on the home page.
4. **Review:** the best 10 moments, ranked. Click a video to play the clip. Drag the orange handles to trim (clips stay 15 to 30 seconds). Edit the title, caption and hashtags for each platform. Click **Approve** or **Skip**.

No Gemini key, or the free daily limit is used up? The scan still finishes using loudness and keywords,
and an orange banner offers to **Re-run the AI step** later.

## Where your data lives

Everything personal lives in `%LOCALAPPDATA%\KonvixKlips` (paste that into File Explorer's address bar):

| File | What it is |
| --- | --- |
| `settings.json` | Your settings, **including your Gemini key**. Never share this file. |
| `konvix.db` | Your sessions and clips |
| `temp\` | Extracted audio and preview videos. Safe to delete. |
| `models\` | The speech model |
| `engine.log` | Error details, for troubleshooting |

Your original recordings are never copied, moved or changed.

## Troubleshooting

| Problem | Try this |
| --- | --- |
| "Python was not found" | Install Python and tick "Add python.exe to PATH", then run `start.bat` again. |
| "ffmpeg is missing" | See step 3 of Install. |
| The page says it can't reach the engine | The black KonvixKlips window was closed. Run `start.bat` again. |
| Something broke after an update | Delete the `engine\.venv` and `ui\dist` folders, then run `start.bat` again. |
| A scan failed | The message says what went wrong. Click **Scan again**. Details are in `engine.log`. |
| Picks don't feel right | Try the slider closer to "Catch everything", or tell Claude so it can tune `engine\konvix\scoring.json`. |

## For developers

- Engine tests: `engine\.venv\Scripts\python -m pytest engine\tests`
- After changing anything in `ui\src`, rebuild the screens with `cd ui` and then `npm run build`, or use `npm run dev` for live reload at `http://localhost:5173` while the engine runs.
