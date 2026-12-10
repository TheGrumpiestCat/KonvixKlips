# KonvixKlips

A free app for your own PC that listens to long gaming recordings, finds the best moments, and lines them
up as short vertical clips for TikTok, YouTube Shorts and Instagram Reels.

Everything runs on your PC. Only the *text* of what's said near each moment is sent to Google Gemini to
judge it. Your video and audio never leave your computer.

## Install

1. Go to the [latest release](https://github.com/TheGrumpiestCat/KonvixKlips/releases/latest) and download
   **`KonvixKlips-Setup-<version>.exe`** (about 200 MB).
2. Run it. Windows will probably show a blue **"Windows protected your PC"** box, because the installer isn't
   signed (signing costs money every year). Click **More info**, then **Run anyway**.
3. Click through the installer. It installs just for you (no admin password) and adds a **KonvixKlips** desktop
   shortcut. Tick **Start KonvixKlips now** at the end.

Nothing else is needed: Python, ffmpeg and the downloader are built in.

**Updates:** KonvixKlips updates itself. Every time it starts it checks GitHub; when a newer version is out it downloads
it in the background and installs it the next time you start KonvixKlips (a small progress window shows for
about a minute, then the app opens). A banner also offers **Update now**. Your sessions, clips, settings and key
are kept. (Version 1.0.0 can't update itself yet: install 1.0.1 by hand once.)

**Uninstall:** Windows Settings → Apps → KonvixKlips → Uninstall. Your data folder (see below) is left alone,
so delete it yourself if you want everything gone.

## Run it

Double-click the **KonvixKlips** desktop shortcut (or find it in the Start menu).

- Your browser opens at `http://127.0.0.1:47821`. The app is only reachable from this PC.
- While it runs, an orange **K** sits by the clock (bottom right; if you don't see it, click the **^** arrow
  there). Click it to open the page again; right-click it and choose **Quit KonvixKlips** to stop it.
  Closing the browser tab doesn't stop it, so scans keep going.
- Clicking the shortcut again while it's running just opens the browser again.

The first scan also downloads the speech model (about 460 MB, once).

## Run it from the source code (developers)

You need these free programs installed once:

1. **Python 3.11 or newer** from [python.org](https://www.python.org/downloads/). During install, tick **"Add python.exe to PATH"**.
2. **Node.js (LTS)** from [nodejs.org](https://nodejs.org/). Only needed to build the screens.
3. **ffmpeg**: download `ffmpeg-release-essentials.zip` from [gyan.dev](https://www.gyan.dev/ffmpeg/builds/),
   open the zip, and copy `ffmpeg.exe` and `ffprobe.exe` from its `bin` folder into `tools\ffmpeg\` in this project.

Then double-click **`start.bat`**. The first start takes a few minutes while it installs the Python libraries
and builds the screens.

## Using it

1. **First run:** a short setup asks for your free Gemini key (it shows you how to get one) and where finished clips should go. You can skip it and come back from the settings panel.
2. **New session:** click **Choose a recording…** (or paste a link to your own Twitch or YouTube video and click **Download**; it's saved in your export folder's `Downloads` folder), pick the game, tell it which audio track is your mic, Discord, or game sound, and pick how picky it should be. Click **Start scan**.
3. A progress bar shows each step. You can close the browser tab; the scan keeps going. Reopen it from the **Library** on the home page.
   When it's done, a Windows notification pops up; click it to jump to the results.
4. **Review:** the best 10 moments, ranked, each shown the way the finished clip will look (vertical, blurred
   background, subtitles, watermark). Click a video to play the clip.
   - Drag the orange handles to trim (clips stay 15 to 30 seconds).
   - Change the subtitle highlight color, size, or the swear-word censor in the bar above the clips. Previews update instantly.
   - In the bar above the clips, **Gameplay** makes the game bigger on the phone screen: **Fit** shows all of it,
     **Bigger** and **Full screen** cut off the sides. Tick **Split screen** (off by default) to fill the phone without cutting anything: the
     whole game on top and a zoomed-in close-up of the middle (your crosshair) underneath. **Title on video** puts the clip's title at the top in the
     subtitle style (emoji are left out).
   - Drag **Volume** to make a clip quieter or louder (up to 200%). The preview and the exported clip both change.
   - If you recorded Mic and Discord on separate tracks, pick whose words become subtitles on each clip.
   - Click **Edit subtitles** to fix a misheard line: type the fix and click outside the box (or press Enter).
     Clear a line to remove it. **Undo all my subtitle fixes** brings back what was heard.
   - Edit the title, caption and hashtags for each platform. Click **Approve** or **Skip**.
5. **Export:** click **Export approved clips**. Each one becomes a 1080×1920 MP4 in your export folder,
   ready to upload. Then use the **Copy … caption** buttons on each card to paste the caption and hashtags into
   TikTok, Shorts or Reels. KonvixKlips never posts anything itself.

**Library:** every session is listed on the home page with its clip counts. Opening one shows its clips
straight away, no re-scan. If a recording was moved or deleted it says **Recording missing**; open the session
and click **Find the recording…** to point to its new place. **Clean up now** deletes temporary audio and
preview files (they're made again when needed); files older than 14 days are cleaned up automatically.

**Share your settings:** in Settings, **Export settings** saves your subtitle style, caption tone, censor and
watermark to a file. A friend clicks **Import settings…** to load it. Your Gemini key is never in that file.

**Watermark:** in Settings, upload a PNG (a logo with a see-through background works best), then pick the
corner, size and opacity. Tick or untick **Watermark** in the export bar for each export.

No Gemini key, or the free daily limit is used up? The scan still finishes using loudness and keywords,
and an orange banner offers to **Re-run the AI step** later.

## Where your data lives

Everything personal lives in `%LOCALAPPDATA%\KonvixKlips` (paste that into File Explorer's address bar):

| File | What it is |
| --- | --- |
| `settings.json` | Your settings, **including your Gemini key**. Never share this file. |
| `watermark.png` | Your watermark image |
| `konvix.db` | Your sessions and clips |
| `temp\` | Extracted audio and preview videos. Safe to delete (or use **Clean up now**). |
| `update.json` | When the app last checked GitHub for a new version |
| `update\` | A downloaded update, waiting to be installed |
| `models\` | The speech model |
| `engine.log` | Error details, for troubleshooting |

Your original recordings are never copied, moved or changed.

## Troubleshooting

| Problem | Try this |
| --- | --- |
| Anything goes wrong | The message says what happened and what to try. Click **Copy error report** and paste it to whoever is helping you (it never contains your key or folder names). |
| "Windows protected your PC" when installing | Click **More info**, then **Run anyway** (see Install). |
| The page says it can't reach KonvixKlips | KonvixKlips was quit. Start it again from the desktop shortcut. |
| A link won't download | The message says why. Private or members-only videos can't be downloaded; download them yourself and choose the file. In the installed app the downloader updates with each new KonvixKlips version. |
| A scan stopped because KonvixKlips was closed | Open the session and click **Resume the scan**. Finished steps aren't redone. |
| "Python was not found" (source code only) | Install Python and tick "Add python.exe to PATH", then run `start.bat` again. |
| "ffmpeg is missing" (source code only) | See "Run it from the source code". |
| Something broke after updating the source code | Delete the `engine\.venv` and `ui\dist` folders, then run `start.bat` again. |
| The page looks old after an update | Press Ctrl+F5 to reload it. |
| No subtitles on a clip | Nobody talked in it, or the wrong track is labeled Mic/Discord. Try "Subtitles from: Everyone". |
| Picks don't feel right | Try the slider closer to "Catch everything", or tell Claude so it can tune `engine\konvix\scoring.json`. |

## For developers

- Engine tests: `engine\.venv\Scripts\python -m pytest engine\tests`
- After changing anything in `ui\src`, rebuild the screens with `cd ui` and then `npm run build`, or use `npm run dev` for live reload at `http://localhost:5173` while the engine runs.

## Making a release

You need everything from "Run it from the source code", plus **Inno Setup 6** (free, from
[jrsoftware.org](https://jrsoftware.org/isdl.php)).

1. Open `engine\konvix\paths.py` and raise `VERSION` (for example `1.0.0` to `1.0.1`). Make sure
   `ui\src\patchNotes.js` has an entry for that version, with new things under `features` and fixed things
   under `fixes` (it's what the Patch notes tab shows). Commit it.
2. Double-click **`build.bat`**. After a few minutes it prints
   `Done: installer\Output\KonvixKlips-Setup-<version>.exe`.
3. Install that file on your own PC once and check it starts.
4. On GitHub, open the repo, click **Releases → Draft a new release**. Under **Choose a tag** type the version
   with a `v` in front (`v1.0.1`) and pick **Create new tag**. Give it a title, write a line about what changed,
   drag the `KonvixKlips-Setup-<version>.exe` file into the box, and click **Publish release**.

To try an installer without touching your own KonvixKlips, build a test copy:
`ISCC /DTest /DAppVersion=1.0.2 installer\KonvixKlips.iss` makes "KonvixKlips Test", which installs, updates and
uninstalls completely separately.

Every installed KonvixKlips (1.0.5 or newer) downloads it the next time it starts and installs it the start after that. Older versions check once a day.
