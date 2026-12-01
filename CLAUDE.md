# KonvixKlips: notes for Claude Code

The full design is in `SPEC.md`. This file records the decisions made while building and the current state.

## Current stage

**Stage 1 (upload, detect, review): built, waiting for the owner's confirmation.** Do not start Stage 2 until the owner says so.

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
| Gemini keys may not start with `AIza` (the owner's starts with `AQ.`) | Don't validate key format; just test it. |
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

## Layout

```
start.bat                 sets up on first run, then starts the engine (opens the browser)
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
  pipeline.py             runs the passes in order
  scoring.json            signal weights (tune here)
  keywords.json           fallback phrases and swear words
engine/tests/             pytest checks for the pure logic
ui/src/                   React: pages/FirstRun, Home (new session + sessions list), Review; components/
```

## Not built yet (later stages)

- Stage 2: live subtitle overlay, export, watermark, censor, Windows notification, "Copy caption" buttons, export toolbar.
- Stage 3: links (yt-dlp), kill-feed presets (pass 2b).
- Stage 4: Library screen, temp cleanup, settings export/import, installer, update check, "Copy error report", resuming interrupted scans (for now: "Scan again", which reuses cached audio and transcripts).
