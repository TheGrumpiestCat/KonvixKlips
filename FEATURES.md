# Features for the next update

The owner collects features here before the next release. **Don't build a release (raise the version, run
build.bat, push, or publish) until the owner says so.**

## Planned for the next update

- [ ] **Skip instrumental outro music** at the end of recordings. Waiting for a sample: the owner's friend has a
  recording with the outro. Gemini only ever gets the transcript text, and instrumental music has no words, so
  the app has to detect the music itself (on the PC) and drop those moments. Put the recording (or its last
  few minutes) in `samples/` and say roughly when the music starts, then tune the detector on it.

## In 1.0.2

- [x] **Volume slider on each clip** (built 2026-12-07): 0-200%, changes the preview and the exported clip.
- [x] **No black command window** (built 2026-12-07): the installed app runs without a console; an orange K
  by the clock opens the page (click) or quits it (right-click → Quit KonvixKlips).
- [x] **Title on the video** (built 2026-12-07): the clip's title in the subtitle style at the top, the whole clip.
  "Title on video" checkbox in the bar above the clips. Emoji are left out (the font has none); censored with the rest.
- [x] **Bigger gameplay** (built 2026-12-07): "Gameplay" in the bar above the clips: Fit / Bigger (fills ~3/4,
  sides cut) / Full screen (fills it all, more cut). Preview and export follow it.
- [x] **Split screen** (built 2026-12-07): a **Split screen** checkbox in the bar above the clips,
  off by default (the Gameplay size is greyed out while it's on). The whole game (nothing cut)
  in a band at the top and a 2x close-up of the middle below, so the phone is filled without losing anything.
- [x] **Preview text size fixed**: preview subtitles were about 1.4x bigger than in the exported clip; now they match.

## Ideas from earlier (not planned unless moved up)

- Kill reading for Fortnite, Warzone and Apex (needs screenshots from those games in `samples/`).
- Make **Update downloader** work in the installed app (needs the owner's OK to download `yt-dlp.exe`).
