# KonvixKlips: notes for Claude Code

The full design is in `SPEC.md`. This file records the decisions made while building and the current state.

## Current stage

**All 4 stages are done and confirmed.** v1.0.0 released on GitHub 2026-12-04. v1.0.1 (icon, auto-update, subtitle fixes) released 2026-12-07. v1.0.2 (volume, tray icon, title on video, gameplay size, split screen) was built but never published; it all ships in v1.0.3 with the Library tab, timeline seeking and the memory fixes (released 2026-12-07). v1.0.4 (patch notes, Library sections, missing-recording purge, animations, loading screen, For Honor, Windows tuning and security) released 2026-12-08. v1.0.5 (update check every launch, version label, tab closes on quit, clearer update banner, patch notes categories, plain ffmpeg errors) released 2026-12-10. Next features are collected in FEATURES.md; release only when the owner says. Owner: small Stage 2 refinements can come later.
Built: Library, settings transfer, error reports, resume, update check, installer. Pushed to github.com/TheGrumpiestCat/KonvixKlips; releases v1.0.0 and v1.0.1 have the installers.

## The owner

Very little coding experience. Explain in plain English, say exactly what to click to test, and ask a short question when the spec doesn't cover something.

## Hard rules (from SPEC.md)

- Engine binds to 127.0.0.1 only. No telemetry. Only transcript text goes to Gemini.
- The Gemini key lives only in `%LOCALAPPDATA%\KonvixKlips\settings.json`. Never log it, print it, put it in an error message, or commit it. The API never returns it (`settings.public`).
- Never load a whole recording into memory. Stream through ffmpeg; read raw audio in chunks.
- Free tools only. The repo will be public.
- One stage at a time; commit small working steps.

## Decisions made during Stage 1

| Decision | Why |
| --- | --- |
| Recordings are picked with a native Windows file dialog (tkinter, opened by the engine), not browser upload or drag-and-drop | A browser upload would copy 10 GB+ files and can't give the real path; the spec says to store paths, never copy. Owner agreed. |
| Default Gemini model `gemini-flash-latest`, editable in settings. If Google says a model doesn't exist (404), the engine lists the key's models, switches to the newest general Flash model and saves it (`judge.find_model`) | `gemini-2.5-flash` was already retired for the owner's key in Nov 2026; model names keep changing. |
| When Gemini says "busy" (HTTP 5xx), a scan switches to Flash-Lite for the rest of that scan (`judge.backup_model`; an older Flash if the key has no Lite model), else waits 30 s and retries once, else falls back to keywords. The key test counts "busy" as a working key. | Owner asked for it; the newest Flash is often overloaded on the free tier (seen Nov 2026). |
| Whisper loads with `local_files_only` once downloaded; Hugging Face telemetry and the symlink warning are off | Stay local: no website contact per scan, works offline. |
| Review shows a note when a scan had no voice track or heard no speech (`main.speech_note`) | The owner's first real test was a Snipping Tool recording with no mic; silent clips looked like a bad scan. |
| Gemini keys may not start with `AIza` (newer keys use other prefixes) | Don't validate key format; just test it. |
| ffmpeg 9.1 "essentials" build from gyan.dev in `tools/ffmpeg/` (git-ignored) | Owner agreed to the download. |
| Scans run on one background **thread** in the engine process, not a separate process | Simpler; ffmpeg and Whisper do the heavy work outside Python's lock, so the UI stays responsive. Cancel = flag + kill ffmpeg. |
| Pass 1 extracts each used track once to 16 kHz mono raw files in `temp/session<id>/` (about 115 MB per track per hour) | Reads the big file only once; Whisper then slices windows from the raw files. A free-disk check runs first. |
| Extra track labels: "Everything mixed together" and "Don't use" | Many OBS setups have a full-mix track 1; without "Don't use" it would be counted twice. |
| Previews are 540p MP4s of the peak ± 25 s, made for the top 10 at the end of a scan and on demand for others | Browsers can't play many recording formats or multi-track files. Trim handles are limited to that 50 s range. |
| Pass 1 detection: loudness per second vs a 60 s rolling median. Threshold 15 dB ("only the best") to 5 dB ("catch everything"), balanced = 10 dB. At most 40 candidates per hour. | Keeps Whisper and Gemini work bounded. |
| Minimum score shown: 30 / 15 / 0 for the slider's ends and middle | Spec: the slider also moves the minimum score. |
| Kill-feed weight is always dropped and the rest rescaled in Stage 1 | No game presets until Stage 3 (marked `shortcut:` in `pipeline.py`). |
| Gemini is sent 8 candidates per request, retried once on bad JSON or a per-minute limit (after 30 s) | Free-tier request limits. Any failure falls back to `keywords.json` for the rest. |
| Requests whose Host or Origin isn't the app's own are refused (`main.py` middleware) | Stops other websites from talking to the local engine. |
| Transcripts are cached per session, track, window and Whisper model | Re-opening or re-running the AI step never re-transcribes. |

## Decisions made during Stage 2

| Decision | Why |
| --- | --- |
| The engine builds the captions once (`subtitles.chunks`: 2-4 words, a new one after a 0.6 s pause or sentence end, each word with its censored form). The preview overlay (`Captions.jsx`) and the export's ASS file both use them. | Spec: preview and export must look the same. One source means they can't drift apart. |
| Subtitle font Arial Black (ships with Windows), white with black outline, centered at y=1290 on the 1080x1920 frame. Sizes S/M/L = 72/90/110 px. The highlight color is a setting (default orange `#ff7a1a`). | Spec: large, bold, white, neon highlight, lower-middle. The preview uses the same numbers scaled with CSS container units. |
| Censor keeps the first letter (`f***`). Swear list is in `keywords.json`. | Matches the spec's example. |
| Candidate transcript windows now cover the whole preview range (peak ± 25 s, was -20/+15). Older sessions transcribe the missing part on demand when subtitles are first opened. | Subtitles must exist wherever the trim handles can go. |
| The speaker choice (Everyone / Mic only / Discord only) changes the **subtitles** only. The export audio always mixes every used track (game 0.8, voices 1.0, limiter at 0.95). | The spec calls it a "speaker selector for subtitles". Dropping friends' audio from the clip would be surprising. The selector only shows when there are separate Mic and Discord tracks. |
| Export: blurred background made at quarter size (gblur, brightness -0.3) and scaled up; gameplay scaled to fit 1080 wide; x264 `veryfast` CRF 20, High profile, yuv420p, AAC 160k, `+faststart`, 30 fps or lower. | Phone-friendly and quick on a CPU. |
| Files are written as `.part` and renamed when done; the `.ass` file is deleted in `finally`. Name: `<game> - <title> - <session date>.mp4`, title from the TikTok title, ASCII-safe, " (2)" if taken. | No half-written or leftover files, even on cancel. |
| Watermark: one PNG in app data (`watermark.png`), max 5 MB, PNG signature checked. Corner, size (5-60% of width), opacity and "on by default" are settings; the export toolbar checkbox starts from that setting. 40 px margin. | Spec. |
| Exports are jobs like scans (`sessions.job` = scan / ai / export), so they get progress, cancel and survive closing the tab. | Spec: every long task is a job. |
| Windows notification when a scan or export finishes, through Windows PowerShell's built-in toast system (`notify.py`); clicking opens the Review page. | No extra install. Shows under PowerShell's name until the Stage 4 installer registers an app ID (`shortcut:` comment). |
| "Caption tone" is a free-text setting (default "hype and funny") passed into the Gemini prompt. | The spec lists the setting but no options, so no invented presets. |
| Non-API responses are sent with `Cache-Control: no-cache`. | After an update the browser was showing the old UI. |
| Fixing misheard words by clicking them is not built. | Optional in the spec for Stage 2; can come later. |
| A Gemini timeout ("slow") switches to Flash-Lite like "busy" does. Batches are 5 moments, 180 s timeout. `ai_fallback` stores how many moments fell back to keywords, and the banner shows that number. | The owner's re-run timed out on Flash and the whole scan silently fell back. |
| Badges are relative: "Loud scream" goes to moments at or above the recording's 75th-percentile reaction (never below 0.6). With voices only on a mixed track, a peak with nobody talking (−2 to +5 s) counts 0.4×. "Fail" comes from Gemini's new `fail` 0-10 score (keywords in fallback); game-sound jumps only add 0.6× (0.3× on a mixed track). Fail badge at ≥ 0.6. "Loud scream" also needs Gemini hype ≥ 7, because a naturally loud talker looks the same as a scream. Each card says "Judged by Gemini" or "Keywords only". On mixed-track-only recordings loudness counts half toward the score (owner: a loud talker kept outranking better clips). | On a single mixed-track recording, gunfire put "Loud scream" on most clips and "Fail" on 63 of 68. |

## Decisions made during Stage 3

| Decision | Why |
| --- | --- |
| Downloads go to `<export folder>\Downloads` | Owner chose it. Half-downloaded pieces go to `temp/download` and are wiped after every try. |
| yt-dlp runs as a subprocess of the engine's own Python (`python -m yt_dlp`), one download at a time in its own thread, outside the scan queue | Cancel = kill the process. "Update downloader" pip-updates it and works without a restart. Downloads are network-bound, so they don't wait behind scans. |
| Only `youtube.com`, `youtu.be` and `twitch.tv` links are accepted; the link goes after `--` | Spec: own Twitch/YouTube videos only; a link can't be read as a yt-dlp option. |
| Format: best video up to 1080p plus best audio, merged into MKV | The export is 1080 wide, so more is wasted download. |
| `start.bat` re-installs requirements when `requirements.txt` differs from `.venv\installed.txt` | Existing installs pick up new libraries (yt-dlp) automatically. |
| "Copy error report" (`download.report`) is built for link errors now: version, step, error text with folders cut down to the file name | Stage 3 "done when" needs it. Stage 4 extends it to every error. |
| Kill-feed presets: Rainbow Six Siege only for now | Owner only plays Siege; other games keep audio and speech only until samples exist. |
| Siege pass 2b reads the yellow score pop-up ("+100 / Kill" means *you* got a kill) and the centre banners (WON ROUND, VICTORY, YOUR TEAM WINS), not the name tags in the kill feed | The pop-up only shows your own kills; the feed also shows teammates' and enemies' kills, which are weaker clip signals. Checked against the owner's 9 screenshots (`tests/test_screen.py`, skipped when `samples/` is missing). |
| RapidOCR 3 (models bundled in the package, no download) at 1 fps on 1280x720 frames, inside candidate windows only. Events are cached in `candidates.events`. No colour pre-check: the pop-up is yellow in some videos and light blue in others (a yellow-only check missed every kill in the owner's first real video). | About 15 s per candidate (~10 min per hour of recording). Re-running the AI step doesn't read the screen again. |
| Kill feed signal: 0.5 per kill within ±15 s of the peak, +0.6 for a win, capped at 1. Events are also listed in the Gemini transcript. | Weight stays 0.15 (scoring.json). Badge at ≥ 0.5 = one kill or a win. |
| Samples go in `samples/` (git-ignored) | Screenshots show gamertags; the repo is public. |

## Decisions made during Stage 4

| Decision | Why |
| --- | --- |
| (Replaced in v1.0.2 by a Library tab of exported clips.) The Library is the session list on the home page (clip / approved / exported counts, "Recording missing" badge), not a separate page | Opening a session already shows its saved clips without re-scanning. |
| A missing recording blocks scanning, new previews and export (`pipeline.need_original`); "Find the recording…" re-links it if the length matches within 2 s. Cached previews still play. | Spec: warn and disable until re-linked. |
| Temp cleanup (`cleanup.py`): everything in `temp/` except folders of a running job and the download folder. Files untouched for 14 days go at start-up; "Clean up now" deletes all and shows the size first. Subtitles re-extract audio only if the transcript isn't cached. | Spec default 14 days; transcripts and screen events live in the DB, so temp files are always re-makeable. |
| Settings export/import: caption tone, subtitle style, censor, watermark settings + the PNG (base64). Never the key, export folder or models. Every imported value is checked. | Spec; a settings file can come from someone else. |
| One `jobs.report()` builds every error report (version, step, error; folders cut to file names; the key replaced if it ever appears). API errors carry `report`; failed jobs store `sessions.error_report`; `ErrorMsg.jsx` shows the message + "Copy error report" everywhere. | Spec: every failure gets the button. |
| "Resume the scan" re-runs the scan, which reuses extracted audio, transcripts and now screen events (copied over by window). | Spec's resume, without a separate resume code path. |
| Update check (`update.py`): GitHub's latest release of TheGrumpiestCat/KonvixKlips, at most once a day, in the background, cached in `update.json`. The banner only links to a URL on that repo. | Spec. Nothing about the user is sent; failures (offline, no release yet) are silent. |
| Installer: PyInstaller one-folder build (`konvixklips.py` entry) + Inno Setup (`installer/KonvixKlips.iss`), per-user install to `%LOCALAPPDATA%\Programs\KonvixKlips`, no admin. `build.bat` does it all. About 200 MB. | Spec. Per-user so no admin prompt and the app folder stays writable. |
| The installed app runs its built-in yt-dlp (`KonvixKlips.exe --yt-dlp`). "Update downloader" says it updates with the app. A `tools/yt-dlp.exe` next to the app is used instead when present (it can self-update). | Downloading yt-dlp.exe at build time was blocked by a permission check; the owner can allow it later. |
| The Start-menu shortcut sets AppUserModelID "KonvixKlips", so installed notifications show the app's name. | Was a Stage 2 `shortcut:`. |
| Tested: silent install into a scratch folder, run with Python/Node/ffmpeg off PATH and scratch app data: engine, UI, second launch, built-in yt-dlp, full Siege scan, export, uninstall. Not tested on a second PC. | |

## Decisions made after release (v1.0.1)

| Decision | Why |
| --- | --- |
| App icon: a red-to-orange neon "K" on a dark rounded square (`installer/KonvixKlips.ico`, `ui/public/favicon.png`), used for the exe, installer, uninstall entry and browser tab | Owner: the default Windows icon looked ominous. |
| Automatic updates (installed app only): the daily check downloads the new installer to `update\` (`.part`, then renamed; size and GitHub's SHA-256 checked) and runs it with `/SILENT` the next time the app starts. "Update now" does the same right away, refused while a scan, export or download runs. A `.tried` marker means each installer is tried once; if the app comes back on the old version it starts normally. The installer's `[Run]` entry with `Check: WizardSilent` starts the app again. | Owner asked for automatic updates, replacing the spec's "never download without a click". Installing at start-up means it never interrupts work. |
| Version 1.0.0 only has the old banner, so it can't update itself: 1.0.1 has to be installed by hand once. | |
| Subtitle fixes: "Edit subtitles" on each card lists the clip's caption lines as text boxes. Fixes are stored per clip in `candidates.sub_edits` as {caption start time: text}; `pipeline.clip_captions` applies them for both the preview and the export. Same word count keeps each word's timing; otherwise the words share the line's time. An empty line removes it; "Undo all my subtitle fixes" clears them. Fixes are censored like heard words. | Spec's optional Stage 2 item. A list is easier than clicking words in a moving video; clicking a line jumps the preview there. Keyed by start time so trims keep them; changing the speaker makes new lines, so old fixes stop matching. |

## Decisions made for v1.0.2 and v1.0.3 (1.0.2 was never published)

| Decision | Why |
| --- | --- |
| Per-clip volume 0-200% (`candidates.volume`, NULL = 100%). The export applies it after the track mix and before the 0.95 limiter; the preview plays through a Web Audio gain node so it can go above 100% too. Saved when the slider is let go. | Owner: one slider for both preview and export. |
| The installed app is built `--noconsole`; a tray icon (pystray, `tray.py`) replaces the window: click = open the page, right-click → Quit. Quit runs `taskkill /T` on the engine so ffmpeg and the downloader stop too. Every subprocess already used CREATE_NO_WINDOW. `konvixklips.py` points stdout/stderr at devnull when there's no console. The dev setup keeps its console. | Owner found the black window annoying and chose a tray icon over an in-app Quit button. |
| Gameplay size setting `frame` = fit / bigger / full: gameplay 1080 wide (fit) or 1440 / 1920 tall with the sides cropped (`subtitles.FRAMES`, mirrored in `Captions.jsx`). Global like the subtitle style, in the export toolbar. | Owner wanted the clip to fill more of the phone and to choose each time. |
| Split screen is its own checkbox (`split`, default off) next to the Gameplay size, which it overrides (`settings.layout`); a `frame: "split"` saved by the first version is turned into `split: true`. Layout: the whole game fit into 1080x608 at y=300 and a 2x close-up of the centre (1080x1012 at y=908) below; title middle at y=150, subtitles stay at 1290 (on the close-up). Numbers in `subtitles.SPLIT`, mirrored in `Captions.jsx`. The preview adds a third muted video in an overflow-hidden box, synced like the blurred background. | Owner wanted a bigger clip that cuts nothing, as an on/off setting that starts off; a 16:9 game can't fill 9:16 without cropping, so the close-up repeats the middle instead. |
| Title on video (`show_title`, default on): the first non-empty platform title (`subtitles.clip_title`, also the file name) as an extra ASS line for the whole clip, 80 px, middle at y=520 / 120 / 300 for fit / bigger / full. Emoji stripped (`overlay_title`), censored like subtitles. The engine sends `title_on_video` {plain, censored} so the preview doesn't copy those rules; it updates when the title field is saved (on leaving it). | Owner: title above the video in the subtitle style, whole clip. |
| Preview text uses font-size px / 1.41 and line-height 1.41 | libass sizes Arial Black by its full height (ascent + descent = 1.41 em), so the preview was 1.4x too big since Stage 2. Measured: title 65.4% wide in the preview vs 65.6% in the export. |
| Installer clean-up (`KonvixKlips.iss`): `_internal` and `ui` are wiped before each install (old files can't pile up); `CloseApplications=force` closes this install's running app; `SetupMutex` allows one installer at a time; an older installer refuses to replace a newer installed version; uninstall also deletes `temp` and `update` in the data folder (from `%LOCALAPPDATA%`), keeping sessions, settings/key, watermark and the speech model. | Owner asked to make sure updates clean up and only one version is ever installed, while keeping important data. Tested with a test-identity build. |
| **Installer tests use `ISCC /DTest`** ("KonvixKlips Test": own app ID, folder, shortcuts, Apps entry). Never install a real-ID build for testing; pass Inno arguments as one string and check the installed folder. | Scratch tests with the real ID once installed an unreleased build over the owner's real install and removed its Apps entry. |
| Library tab (`#/library`, `library.py`): exported clips from `candidates.export_path` whose file still exists. Delete = Recycle Bin via `SHFileOperationW` (ALLOWUNDO), then `export_path` is cleared. Show in folder = `explorer /select,"path"` as a plain string. Paths only ever come from the DB, never the browser. The home page list is "Your sessions". | Owner asked for a separate library with delete and "where is it". Recycle Bin so a wrong click can be undone. A re-scan deletes the session's candidates, so its exported clips drop off the Library (files stay on disk). |
| Seeking: clicking or dragging the trim bar outside the handles moves the play position (clamped to the clip); the play head is a keyboard slider (±1 s) | Owner asked to drag to a specific part. |
| Memory: when the job queue is empty after a job, `transcribe.unload()` and `screen.unload()` drop the Whisper model and RapidOCR (~270 MB RAM measured); the preview's play loop redraws at most ~30 times a second; index on `candidates(session_id)` | Owner asked for a leak check. A model loaded for an older session's on-demand subtitles stays until the next job ends. |
| Patch notes tab (`#/notes`): notes per version live in `ui/src/patchNotes.js` (versions newer than the app are hidden, so the next release's notes can be written early). The installer's `CurStepChanged(ssPostInstall)` writes the version it replaced to `{app}\updated_from.txt`; `update.note_upgrade()` at start-up moves it into the `updated_from` setting. The tab shows "New since <that version>" first, then earlier versions. `settings.public` includes `version`. | Owner: someone going from 1.0.1 to 1.0.3 should see more notes than someone going from 1.0.2. The installer is the only thing that knows the old version on every upgrade path. |
| Library sections: Exported clips, then Recordings = scanned sessions + videos in `<export folder>\Downloads` not used by any session ("Scan it" stores the file name in sessionStorage; Home probes it with `{download: name}`, resolved by `library.download_path`, so no folder comes from the browser). | Owner asked for separate sections for exported and not-yet-clipped videos. |
| `library.purge_missing()` (start-up and every Library load): a session whose recording is gone, while its folder still exists, is deleted with candidates, transcripts, previews and `temp/session<id>`. Exported candidates are kept with `session_id=NULL` (so a reused session id never picks them up); the Library's clip query is a LEFT JOIN. Missing folder = unplugged drive = kept. | Owner chose "remove all of it" to save space. The folder check stops an unplugged drive from wiping its sessions. "Find the recording…" now only matters for unplugged drives. |
| Motion is CSS only (end of `styles.css`): `.page` fade per route, `.rise` with `--i` stagger, nav underline, striped progress, export `.clip-dots` (parsed from the "Exporting clip N of M" phase) and `.celebrate` when an export job ends. `prefers-reduced-motion` turns it all off. | Owner asked for smooth minimal transitions, especially for exporting. |
| Windows tuning (`__main__.windows_tuning`): BELOW_NORMAL priority class for the engine (Windows gives child processes it, so ffmpeg too; checked), per-monitor DPI awareness for the tkinter file picker. Whisper `cpu_threads` = physical cores (`transcribe.physical_cores`, GetLogicalProcessorInformation). SQLite `synchronous=NORMAL`. | Owner asked for best Windows 11 performance. Below-normal yields to games but runs full speed when idle; EcoQoS/Efficiency mode was skipped because it also slows idle scans. Measured 6 vs 10 threads on a Ryzen 5 9600X: 2.0 s vs 2.1 s per 50 s window. |
| Security headers on every response (`main.SECURITY_HEADERS`: CSP `default-src 'self'` with `style-src 'unsafe-inline'` for React style props, nosniff, frame DENY, no-referrer, COOP/CORP same-origin, Permissions-Policy), FastAPI docs/OpenAPI off, `server_header=False`, `/assets/*` cached `immutable`. | OWASP FastAPI and HTTP header cheat sheets; Vite's caching advice. Checked: no CSP violations on any page, preview audio and Library video still play. |
| Update check runs at every start (1.0.5), no 24 h gate; a failed check keeps the last cached answer | Owner: 1.0.4 was published 40 minutes after their app's daily check, so it would have waited a day. One request per start is far under GitHub's 60/hour unauthenticated limit. |
| The page pings `/api/ping` every 2 s; after 2 misses it calls `window.close()` and shows a "KonvixKlips was closed" note in case the browser refuses. In-app navigation uses `location.replace` (a capture click handler on `a[href^="#"]` in `App.jsx`, plus the three code spots), so the tab keeps one history entry. | Owner wanted the browser to close on quit. Killing the browser would close the user's other tabs; Chrome/Edge only let a script close a tab it didn't open while its history has one entry. Tested in a throwaway Chrome profile: the app tab closed, a tab with extra history showed the note. |
| `UserError(message, detail="")`: `detail` (ffmpeg output) goes only into the error report via `report_text()`, used by both catch sites (`main.user_error`, `jobs._worker`) | Three messages showed raw ffmpeg output with full folder paths on screen; the report already cuts folders down to file names. Found while tracing UserError in the graphify graph. |
| Installer tests: `$env:LOCALAPPDATA` points at scratch for every test install **and** uninstall, `WaitForExit` not `-Wait`, then stop the test app it starts | Inno records `[UninstallDelete]` paths at install time; a test installed with the real LOCALAPPDATA wiped the owner's temp folder when it was uninstalled. |
| Outro music filter waits for a sample from the owner's friend | Gemini can't hear audio (only transcript text is sent), and the owner's outro is instrumental, so it needs a local music detector tuned on a real recording. |

## Layout

```
start.bat                 sets up on first run, then starts the engine (opens the browser)
build.bat                 builds installer\Output\KonvixKlips-Setup-<version>.exe (PyInstaller + Inno Setup)
installer/KonvixKlips.iss the Inno Setup recipe
engine/konvixklips.py     entry point of the installed app
engine/konvix/
  __main__.py             entry point; second launch just opens the browser
  main.py                 FastAPI routes + serves ui/dist
  paths.py                app data folders, port 47821, ffmpeg location
  db.py  settings.py      SQLite + settings.json
  jobs.py                 background worker, progress, cancel, UserError
  media.py                ffprobe / ffmpeg (probe, audio extraction, previews)
  audio.py                Pass 1 loudness and candidate detection (numpy)
  transcribe.py           Pass 2a faster-whisper (CPU, int8), cached
  judge.py                Pass 2c Gemini + keyword fallback
  score.py                score, badges, smart bounds, merging
  pipeline.py             runs the passes in order; clip_words for subtitles
  subtitles.py            captions, censor, ASS file
  export.py               the 1080x1920 export job
  download.py             paste-a-link downloads (yt-dlp)
  library.py              Library tab: exported clips, Recycle Bin delete, show in Explorer
  cleanup.py              temp files: size, clean, 14-day auto-clean
  update.py               daily GitHub release check, background download, install at start-up
  screen.py               Pass 2b on-screen events (RapidOCR); presets/<game>.json holds the regions
  notify.py               Windows notifications
  tray.py                 the tray icon (open / quit)
  scoring.json            signal weights (tune here)
  keywords.json           fallback phrases and swear words
engine/tests/             pytest checks for the pure logic
ui/src/                   React: pages/FirstRun, Home (new session + sessions list), Review, Library;
                          components/ClipCard (9:16 preview), Captions, TrimBar, SubtitleStyle, WatermarkSettings, ErrorMsg
```

## Not built yet (later stages)

- Stage 3: presets for Fortnite, Warzone and Apex (need samples; owner only plays Siege).
