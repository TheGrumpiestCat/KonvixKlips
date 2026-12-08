# Features for the next update

The owner collects features here before the next release. **Don't build a release (raise the version, run
build.bat, push, or publish) until the owner says so.**

## Planned for the next update

- [x] **Volume slider on each clip** (built 2026-12-07): 0-200%, changes the preview and the exported clip.
- [x] **No black command window** (built 2026-12-07): the installed app runs without a console; an orange K
  by the clock opens the page (click) or quits it (right-click → Quit KonvixKlips).
- [ ] **Skip instrumental outro music** at the end of recordings. Waiting for a sample: the owner's friend has a
  recording with the outro. Gemini only ever gets the transcript text, and instrumental music has no words, so
  the app has to detect the music itself (on the PC) and drop those moments. Put the recording (or its last
  few minutes) in `samples/` and say roughly when the music starts, then tune the detector on it.

## Ideas from earlier (not planned unless moved up)

- Kill reading for Fortnite, Warzone and Apex (needs screenshots from those games in `samples/`).
- Make **Update downloader** work in the installed app (needs the owner's OK to download `yt-dlp.exe`).
