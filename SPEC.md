# KonvixKlips Build Spec

Nov 30, 2026

## Overview

KonvixKlips is a free, local-first web app that scans long gaming recordings, picks the best moments, and exports vertical clips with word-by-word subtitles. Two people use it (the owner and one friend), and each installs their own copy on Windows.

| Area | Decision |
| --- | --- |
| Users | The owner and one friend. Each has their own install, library, settings and Gemini key. No accounts, no cloud. |
| Where it runs | A local engine on each PC. The UI opens in the default browser at a localhost address. No Electron or desktop window. |
| Cost | Everything free: open-source tools plus the free Gemini API tier. Nothing paid, no code-signing certificate. |
| Input | Upload a recording, or paste a link to the user's own Twitch or YouTube video (downloaded with yt-dlp). |
| Recording size | 1 to 4+ hour sessions, file size unknown. Plan for 10 GB and up. Never load a whole file into memory. |
| Audio | Supports separate tracks (game, mic, Discord). Falls back to one mixed track if that is all there is. |
| Games | Kill-feed boost for Fortnite, Warzone, Apex and Rainbow Six Siege. Every other game uses audio and speech only. The user picks the game per session. |
| Output | Vertical 1080x1920 clips, 15 to 30 seconds, gameplay centered over a blurred background, subtitles on screen. |
| Subtitles | English, word-by-word, bold white with the current word in a neon color. Swear-word censor toggle. Speaker handling chosen per clip. |
| Captions | A suggested title, caption and hashtags for TikTok, YouTube Shorts and Instagram Reels, in a hype and funny tone. |
| Look | Dark, near-black, with red and orange neon accents. Name: KonvixKlips. |
| Skill level | The owner has very little coding experience and will rely on Claude Code, so favor simple, well-explained choices over clever ones. |

## Tech stack and architecture

A Python engine does all the heavy work on the user's PC, and a browser UI talks to it over localhost. These are recommended defaults; swap one only if it fails a Stage 1 or 2 test, and explain why.

| Part | Choice | Notes |
| --- | --- | --- |
| Engine | Python 3.11+ with FastAPI | Binds to 127.0.0.1 only, never to the network. No telemetry. |
| UI | React + Vite, built to static files the engine serves | Dark theme with red and orange neon. Keep components simple. |
| Video and audio | ffmpeg and ffprobe, bundled in the installer | Cutting, vertical layout, burning subtitles, audio extraction. |
| Transcription | faster-whisper on CPU (int8), small or base model | Word-level timestamps. Runs only on candidate windows, not the whole file. |
| Audio analysis | numpy plus ffmpeg loudness filters (librosa if needed) | Loudness spikes, sudden jumps, sustained shouting. Run per track. |
| Kill feed and on-screen events | OpenCV plus RapidOCR, with per-game preset files | Sample frames at low fps and only inside the preset's screen regions. |
| AI judging | Gemini API free tier, text only | Model name lives in settings so it can change. Key stays on the PC. |
| Link download | yt-dlp | For the user's own videos only. Show a short reminder in the UI. |
| Storage | SQLite file in the user's app data folder | Library, sessions, clips, settings. Points to original recordings. |
| Background jobs | One worker process, progress sent to the UI by server-sent events | Scans must survive the browser tab being closed. |
| Installer | PyInstaller for the engine, Inno Setup for the Windows installer | Both free. Adds a desktop shortcut that starts the engine and opens the browser. |
| Updates | GitHub Releases on a public repo | The engine checks for a newer version, downloads it and installs it at the next start (owner's choice, Dec 2026). |

General architecture rules:

- Stream and slice files; a 4 hour recording must never be fully loaded into memory.
- Every long task is a job with a status, progress percentage, and the ability to cancel.
- All settings, keys and the database live in the user's app data folder, never in the project folder or repo.

## Detection pipeline

Detection runs in two passes so a 3 hour recording on a CPU-only PC stays practical: a cheap audio scan finds candidates, then only those windows get the expensive speech, vision and AI work.

1. **Probe.** ffprobe the file: duration, audio tracks, resolution, frame rate. Use the track labels the user gave (mic, Discord, game). With one mixed track, treat it as all three.
2. **Pass 1, audio scan.** Extract each track as low-rate mono audio, in chunks. Measure loudness in 1 second windows against a rolling baseline, and flag sudden jumps and sustained shouting. Mic and Discord spikes count as reactions; game-track spikes count as action. Output a list of candidate peaks with timestamps.
3. **Pass 2a, transcribe.** For each candidate, take a window of about 30 to 40 seconds around the peak and transcribe it with faster-whisper (word timestamps, mic and Discord tracks). Cache results so re-opening a session never re-transcribes.
4. **Pass 2b, on-screen events.** If the session's game has a preset, sample frames in the candidate window at 2 to 4 fps, crop the preset's kill-feed and banner regions, and OCR or template-match them. Record events like eliminations and round or match wins.
5. **Pass 2c, AI judging.** Send only transcript text, the game name, and event notes to Gemini, batched. Ask for strict JSON per candidate (see below).
6. **Score, merge, trim.** Combine the signals into a hype score, merge overlapping candidates, set smart clip bounds, and rank. Show the top 10, with a "show more" button for the rest.

### Gemini request

For each candidate, Gemini receives the timestamped transcript, the game, and any on-screen events, and returns JSON with these fields. Validate the JSON and retry once on bad output.

- `funny` (0 to 10): funny or ridiculous things said, banter, roasts.
- `hype` (0 to 10): rage, panic, or hype outbursts.
- `standalone` (0 to 10): whether the moment makes sense with no context. Low scores push the clip down the ranking.
- `reason`: one short sentence, shown on the card.
- `best_start` and `best_end`: suggested trim points in seconds within the window.
- `title`, `caption`, and `hashtags` for each of TikTok, YouTube Shorts and Instagram Reels, in a hype and funny tone.

### Scoring

These weights are starting values. Store them in one config file so they can be tuned without code changes. The reaction and fail signals matter most to this user.

| Signal | Weight | Source | Badge shown |
| --- | --- | --- | --- |
| Reaction volume: screaming, big loud spikes | 0.35 | Pass 1, mic and Discord tracks | Loud scream |
| Hype or rage outburst | 0.20 | Gemini `hype` | Hype |
| Funny or ridiculous line | 0.15 | Gemini `funny` | Funny line |
| Fail or unexpected moment: sudden audio change, tone shift, glitch-like game audio | 0.15 | Pass 1, game track, plus Gemini `reason` | Fail |
| Kill feed or win event (supported games only) | 0.15 | Pass 2b | Kill feed |

Multiply the total by a standalone factor (0.6 to 1.0, from Gemini `standalone`). For games without a preset, drop the kill-feed row and rescale the others to sum to 1.

### Sensitivity, merging and bounds

- **Sensitivity slider** ("only the best" to "catch everything"). It moves the Pass 1 threshold and the minimum score to show. Default is balanced.
- **Merging.** Candidates within 10 seconds of each other, or overlapping by more than 30 percent, become one clip. Keep the highest score and combine the badges.
- **Smart bounds.** Start a few seconds before the peak, at the beginning of the sentence or action that sets it up, snapped to a silence or speech boundary. End shortly after the reaction fades. Clamp every clip to 15 to 30 seconds. Use Gemini's `best_start` and `best_end` as a hint, never as a command.

### When Gemini is unavailable

If the key is missing, invalid, or the free daily limit is hit, do not fail the scan. Fall back to audio scoring plus a keyword list of reaction phrases and swear words, write plain default titles and hashtags, and show a banner on the Review screen saying results are less smart. Offer to re-run the AI step later.

## Screens

Three main screens plus a first-run wizard. Style: near-black background, red and orange neon accents, bold type, large click targets.

### First-run wizard

Shown once on a fresh install. Steps: welcome; get a free Gemini key (a link plus plain step-by-step instructions); paste and test the key; choose the export folder; optional watermark upload. Include one line saying that only transcript text goes to Google and that free-tier data may be used by Google to improve its models. Skippable, and reachable later from the settings panel.

### Home / New Session

A step-by-step wizard with a settings side panel always visible.

1. **Source.** Drop a file or paste a Twitch or YouTube link, with a short reminder to use your own videos.
2. **Game.** Pick from Fortnite, Warzone, Apex, Rainbow Six Siege, or "Other".
3. **Audio tracks.** The app lists the tracks it found. The user labels each as Mic, Discord, or Game.
4. **Options.** The sensitivity slider (default balanced), then Start.

Starting a scan creates a background job. Show a progress bar with the current phase name. When it finishes, send a Windows notification and link to the Review screen.

**Settings side panel:** Gemini key, subtitle style, swear-word censor toggle, watermark image with corner, size and opacity, caption tone, export folder, and export or import of settings.

### Review

A ranked grid of up to 10 clip cards, with a "show more" button. Each card shows:

- A video preview with a live subtitle overlay (HTML overlay, not rendered, so style changes show instantly).
- Hype score and reason badges (Loud scream, Funny line, Hype, Fail, Kill feed).
- Timestamp in the original recording and clip length.
- Suggested title and hashtags, editable, with tabs for TikTok, Shorts and Reels.

Each card also has: draggable trim handles for start and end (keeping the clip within 15 to 30 seconds), a speaker selector for subtitles (everyone, mic only, or Discord only), approve and skip buttons, and a toolbar for exporting approved clips together. If the Gemini fallback was used, show a banner at the top.

### Library

A list of past sessions with game, date, recording name, and clip counts. Opening one reloads its candidates and approved or exported clips without re-scanning. Show a warning badge if the original recording has been moved or deleted. Include a cleanup button for temporary files.

## Subtitles, export and captions

Export produces one finished MP4 per approved clip, ready to upload.

| Item | Spec |
| --- | --- |
| Resolution | 1080x1920 (9:16), H.264 video, AAC audio, 30 fps or the source frame rate if lower. |
| Layout | Full gameplay frame scaled to fit the width, centered, over a blurred and darkened copy of itself filling the vertical frame. Subtitles sit in the lower-middle area, over the blur and the bottom edge of the gameplay. |
| Audio mix | Game track plus the chosen voice tracks, each at a sensible default level, with a light limiter to avoid clipping. |
| Speed | Balanced preset suited to a CPU (for example x264 `veryfast`). Show export progress. |
| Filename | `<game> - <short title> - <date>.mp4` in the export folder, with unsafe characters removed. |

### Subtitles

- Source is the cached word-level transcript for the clip's time range, from the speaker choice made on the card (everyone, mic only, or Discord only).
- Show 2 to 4 words at a time in large bold white text with a dark outline. The word being spoken is highlighted in the neon accent color (orange by default).
- Censor toggle: when on, replace the middle letters of swear words with symbols (for example f\*\*\*), in both the preview and the export.
- Preview uses an HTML overlay driven by the word timestamps. Export burns subtitles in with ffmpeg, by generating an ASS subtitle file with per-word color changes. The two must look the same.
- Let the user fix a misheard word by clicking it in the preview. This is optional for Stage 2 and can ship later.

### Watermark

One uploaded image (PNG with transparency) saved in settings. Choose corner, size and opacity. It is applied per export with an on or off checkbox that defaults to the saved setting.

### Titles, captions and hashtags

Generated by Gemini during judging, in a hype and funny tone with emojis, for TikTok, YouTube Shorts and Instagram Reels. Show them on the card as editable text. After export, show a "Copy caption" button per platform. The engine never posts anywhere on its own.

## Library, storage, settings and errors

- **Library.** SQLite records sessions (recording path, game, date, track labels, sensitivity), candidate clips with scores and badges, approved and exported clips, and cached transcripts. It stores paths to original recordings and never copies them.
- **Missing originals.** If a recording has moved or been deleted, keep the session visible with a warning badge. Previews and exports for it are disabled until the user re-links the file.
- **Temporary files.** Extracted audio, preview proxies and frame samples live in a temp folder inside app data. Delete files older than a set number of days automatically (default 14), and provide a "Clean up now" button that shows how much space it will free. Never delete original recordings or exported clips.
- **Settings export and import.** One button writes a settings file with subtitle style, watermark image, caption tone and censor toggle, and another loads one. The Gemini key is never included in the file.
- **Separate data per PC.** No sharing between installs.
- **Secrets.** The Gemini key is stored only in the local app data folder. It must never be written to the repo, a log, or an error report.

### Errors

Every failure shows a plain-English message that says what went wrong and what to try, with a "Copy error report" button. The report contains the app version, step name, and technical error text. It must not contain the Gemini key or full personal file paths beyond the file name.

| Failure | Behavior |
| --- | --- |
| Corrupt or unsupported video | Say so, name the file, and suggest re-recording or converting. Do not crash the engine. |
| No audio track, or the wrong track labeled | Warn, offer to continue with the tracks that exist, and lower confidence in the badges. |
| Link download fails | Explain the likely cause (private video, region block, yt-dlp out of date) and offer to try again or upload the file. Include a button to update yt-dlp. |
| Gemini key missing, invalid, or limit reached | Fall back to audio and keyword scoring, show a banner, and offer to re-run the AI step later. |
| Not enough disk space | Check before extracting audio or exporting, and say how much is needed. |
| Engine closes mid-scan | On next launch, mark the session as interrupted and offer to resume from cached passes. |

## Installer and updates

Installing is the last stage, but design the engine from day one so it can be packaged: no hard-coded paths, all data in the user's app data folder, and ffmpeg located relative to the engine.

- **Installer.** A Windows installer (Inno Setup, free) that installs the packaged engine and ffmpeg, adds a desktop shortcut and Start menu entry, and offers to launch when done. The installer is not code-signed, so Windows SmartScreen will show a blue warning. The user accepts this: click "More info", then "Run anyway". Put those instructions in the README.
- **Launching.** The shortcut starts the engine in the background and opens the default browser at the engine's local address. Starting a second copy should just open the browser to the running one. Add a tray icon or a clear way to quit the engine.
- **Updates.** The engine checks the public GitHub repo's latest release every time it starts (was at most once a day until 1.0.5, changed at the owner's request). If a newer version exists, the installed app downloads the installer in the background and installs it the next time it starts, with a visible progress window; a banner also offers "Update now". (Changed from "never download or run anything without a click" at the owner's request, Dec 2026.) The repo is public, so no secrets, keys or personal data may ever be committed.
- **Releases.** Document a short, repeatable way to build the installer and publish a GitHub release, written for someone with little coding experience.

## Build stages

Build one stage at a time. Stop at the end of each stage, run the checks, and wait for the owner to confirm before starting the next. After each stage the app must still run.

### Stage 1: Upload, detect, review

Builds the foundation and the core loop, using file upload only.

- Project setup: folder structure, a README written for a beginner, and a `CLAUDE.md` that records the decisions in this spec.
- Engine with job system, progress events, SQLite, and settings storage in app data.
- First-run wizard that saves and tests the Gemini key.
- New Session wizard (source, game, tracks, options) with file upload.
- Detection pipeline passes 1, 2a, 2c, scoring, merging and smart bounds, plus the keyword fallback when Gemini is unavailable.
- Review screen with ranked cards, preview, trim handles, badges, titles and hashtags, approve and skip.

Done when:

- [ ] `start` runs the engine and the site opens in the browser with the dark red and orange theme.
- [ ] A 10 minute test recording and a 2 hour recording both scan without running out of memory.
- [ ] The scan shows a progress bar and survives closing the browser tab.
- [ ] The Review screen shows up to 10 ranked cards with working previews and trim handles.
- [ ] With the Gemini key removed, the scan still finishes and the fallback banner appears.
- [ ] The Gemini key is not present in any file in the project folder.

### Stage 2: Subtitles and export

- Word-level transcript cache and the live subtitle overlay in the preview.
- Subtitle styling, speaker selection per clip, and the censor toggle.
- Vertical 1080x1920 export with the blurred background layout and burned-in subtitles.
- Watermark upload and placement. Export folder, filenames, "Copy caption" buttons, and the Windows notification when a scan finishes.

Done when:

- [ ] An exported clip plays in a phone gallery at 1080x1920 with subtitles that match the preview.
- [ ] The current word highlights in sync with speech to within about a quarter of a second.
- [ ] Turning the censor toggle on changes swear words in both the preview and the export.
- [ ] The watermark appears in the chosen corner, size and opacity.
- [ ] Exporting three clips in a row works, with progress shown and no leftover temp files.

### Stage 3: Link pasting and kill-feed detection

- Paste a Twitch or YouTube link, download with yt-dlp, show download progress, then continue like an upload. Handle failures as listed in the errors table.
- Kill-feed and win-banner detection (pass 2b) for Fortnite, Warzone, Apex and Rainbow Six Siege, built from sample screenshots the owner provides. Keep each game's screen regions and templates in a preset file so more games can be added later.

Done when:

- [ ] A pasted link to a short video downloads and scans.
- [ ] A private or bad link gives a friendly error with the copy button.
- [ ] On the sample recordings for each of the four games, clips with kills or wins get the Kill feed badge, and a clip with none does not.
- [ ] Choosing "Other" for the game still works with audio and speech only.

### Stage 4: Library, settings transfer and installer

- Library screen with past sessions, reopening without re-scanning, warnings for missing originals, and the cleanup button.
- Settings export and import.
- The Windows installer, desktop shortcut, and the GitHub update check and banner.
- Full pass on error messages and the "Copy error report" button.

Done when:

- [ ] The installer works on a PC that has none of the development tools installed.
- [ ] The desktop shortcut starts the engine and opens the site, and a second click reopens the same instance.
- [ ] Reopening an old session shows its clips instantly without re-scanning.
- [ ] Settings exported from one install import into another, without the Gemini key.
- [ ] A newer release is downloaded in the background and installed at the next start (or with "Update now").

## Rules for Claude Code

1. **One stage at a time.** Finish a stage, run its "done when" checks, report the results, and wait for the owner before starting the next.
2. **Plain English.** The owner has very little coding experience. After each stage, say what changed, how to run it, and exactly what to click to test it. Avoid jargon, or explain it in one line.
3. **Stay free.** Use only free tools and the free Gemini tier. Ask before adding any dependency that costs money or needs an account.
4. **Stay local and private.** The engine listens on 127.0.0.1 only. No telemetry. Video and audio files never leave the PC; only transcript text goes to Gemini.
5. **No secrets in the repo.** The repo will be public. Add a `.gitignore` for app data, keys, recordings and exports. Never log or print the Gemini key.
6. **Handle huge files.** Stream, slice and cache. Never load a whole recording into memory. Check free disk space before big operations.
7. **Own videos only.** Link download is for the owner's own content. Keep the reminder in the UI and do not add features aimed at bulk-downloading other creators' videos.
8. **Ask, do not guess.** Kill-feed regions and templates need the owner's sample screenshots. If a decision is missing from this spec, ask a short question instead of inventing an answer.
9. **Keep it working.** Commit small, working steps with clear messages. If a change breaks the app, fix or revert it before moving on.
10. **Keep the notes current.** Maintain `CLAUDE.md` with decisions and the current stage, and a beginner-friendly `README.md` with install, run and troubleshooting steps.

## Starter prompt for Claude Code

Setup: create an empty project folder, export this doc as Markdown, save it in that folder as `SPEC.md`, open Claude Code in the folder, and paste the prompt below.

```
I want to build KonvixKlips, a free local web app for Windows that scans long gaming recordings, finds the best moments, and exports vertical 9:16 clips with word-by-word subtitles. Two people will use it (me and a friend), each with our own install.

The full design is in SPEC.md in this folder. Read all of it before doing anything. It lists every decision we made, the tech stack, the detection pipeline, the screens, four build stages with "done when" checks, and rules you must follow.

I have very little coding experience, so please explain things in plain English, tell me exactly how to run and test each step, and ask me a short question whenever something is missing from the spec instead of guessing.

First, do not write any code. Instead:
1. Tell me in a few sentences how you understand the project.
2. List any questions or risks you see in SPEC.md, especially for running Whisper, ffmpeg and OCR on a CPU-only Windows PC and for handling recordings of 10 GB or more.
3. Show a short plan for Stage 1 (upload, detect, review) with the folder structure you propose.

Wait for my answer before you start building. Then build Stage 1 only, run its "done when" checks, and report the results. Do not start Stage 2 until I say so.

Things to remember throughout: keep everything free, keep the engine local (127.0.0.1 only), never put my Gemini key or any secret in the project or the public GitHub repo, and keep CLAUDE.md and README.md up to date as we go.
```

What to have ready for later stages:

- **Stage 1:** a free Gemini API key and one or two real recordings with a few moments you would have clipped yourself. This is how you can judge whether the picks are good.
- **Stage 3:** a few screenshots from each of Fortnite, Warzone, Apex and Rainbow Six Siege showing the kill feed and win screens, plus a short recording of each.
- **Stage 4:** your GitHub account and the name of the public repo.
