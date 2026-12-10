# Features for the next update

The owner collects features here before the next release. **Don't build a release (raise the version, run
build.bat, push, or publish) until the owner says so.**

## Planned for the next update

- [ ] **Skip instrumental outro music** at the end of recordings. Waiting for a sample: the owner's friend has a
  recording with the outro. Gemini only ever gets the transcript text, and instrumental music has no words, so
  the app has to detect the music itself (on the PC) and drop those moments. Put the recording (or its last
  few minutes) in `samples/` and say roughly when the music starts, then tune the detector on it.

## Built for the next update (1.0.5)

- [x] **Update check at every launch** (built 2026-12-08): the app asks GitHub for a new version every time it
  starts (it was at most once a day), so a release downloads at the next start and installs at the one after.

- [x] **Version number at the top right** (built 2026-12-09): e.g. "v1.0.5", in grey next to the tabs.
- [x] **Closing the tab on quit** (built 2026-12-09): when KonvixKlips quits (tray → Quit, or an update), its
  browser tab closes. Only the app's own tab, never the whole browser. Moving between pages no longer adds
  browser history (browsers only let a page close its own tab when it has one history entry), so the Back
  button doesn't go back between KonvixKlips pages. A tab that can't close shows "KonvixKlips was closed".
- [x] **Clearer update banner** (built 2026-12-09): while the installed app downloads an update by itself, the
  banner says "Downloading… in the background" (it showed a "Download" button for the installer, which the owner
  clicked by mistake). The finished banner explains that Update now closes, updates and reopens the app. The page
  asks every 5 s instead of 30 s. The manual download link only shows if the background download failed.
- [x] **Patch notes split into Features and Bug fixes** (built 2026-12-09), for every version.
- [x] **Plain error messages for ffmpeg failures** (built 2026-12-10): export, preview and audio-reading errors no
  longer show ffmpeg's raw output (with full folder paths) on screen. `UserError(message, detail)` keeps the
  detail for "Copy error report" only, where folders are cut down to file names.

## In 1.0.4

- [x] **Patch notes tab** (built 2026-12-08): "Patch notes" at the top lists what changed in each version. After an
  update it starts with "New since <the version you had>", so someone coming from 1.0.1 sees more than someone
  coming from 1.0.2. New releases need an entry in `ui/src/patchNotes.js`.
- [x] **Library sections** (built 2026-12-08): **Exported clips** and **Recordings**. Recordings lists scanned
  recordings (Show in folder, open the session) and videos in the Downloads folder that haven't been scanned yet,
  with **Scan it** (opens New session with that video).
- [x] **Missing recordings are removed** (built 2026-12-08): when a recording was moved or deleted, its session,
  found moments, transcripts, previews and extracted audio are deleted (at start-up and when the Library opens).
  Exported clips stay. If the recording's whole folder is missing (an unplugged drive), nothing is removed.
- [x] **Animations** (built 2026-12-08): pages fade in, cards and lists slide in one after another, buttons and the
  tabs move smoothly, progress bars have moving stripes. Exporting shows one tile per clip that fills in as each
  finishes, then a "ready!" screen with a pop and sparks. All off when Windows' "Animation effects" is off.
- [x] **Loading screen** (built 2026-12-08): when the app opens, the K icon pops in over a dark orange glow with
  "KonvixKlips" and a glowing loading bar (about 1.3 s, longer only if the engine is slow), then fades into the page.
  Shown once per browser tab, so refreshing doesn't show it again.
- [x] **For Honor in the game list** (2026-12-08): audio and speech only, like "Other", until there are screenshots to read kills from.
- [x] **Windows 11 tuning and security** (2026-12-08): the engine (and every ffmpeg it starts) runs at below-normal
  priority, so games stay smooth during a scan or export; Whisper uses the physical core count (6 on the owner's
  Ryzen 5 9600X instead of 10, measured slightly faster); the file picker is DPI-aware (sharp at 125%+ scaling);
  SQLite uses `synchronous=NORMAL` (SQLite's advice for WAL); built UI files are cached for good, the page is
  re-checked. Security: Content-Security-Policy and other security headers, no `/docs` or `/openapi.json`, no
  Server header, watermark uploads over 5 MB refused before being read.
  Not done, on purpose: GPU (NVENC/AMF/QSV) export (needs per-card quality tuning, and the 15-30 s clips are
  already quick on the CPU), Windows "Efficiency mode" (it would also slow scans when the PC is idle).

## In 1.0.3 (1.0.2 was built but never published, so its features ship here)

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
- [x] **Library tab** (built 2026-12-07): "Library" at the top of the page lists every exported clip that's still
  on disk, newest first, with a player. **Show in folder** opens File Explorer with the file selected; **Delete**
  moves the file to the Recycle Bin (so it can be got back) and takes it off the list. The home page's list is
  now called "Your sessions".
- [x] **Jump to any point in a clip** (built 2026-12-07): click or drag anywhere on a clip's timeline bar (not on the
  orange handles) to move the play position; the white dot shows where you are. Arrow keys work on it too.
- [x] **Lighter on memory** (2026-12-07): the speech model and screen reader are unloaded when no scan is running
  (about 270 MB of RAM back while the app sits in the tray); fewer redraws while a clip plays; a database index for
  the session list.
- [x] **Preview text size fixed**: preview subtitles were about 1.4x bigger than in the exported clip; now they match.

## Ideas from earlier (not planned unless moved up)

- Kill reading for Fortnite, Warzone and Apex (needs screenshots from those games in `samples/`).
- Make **Update downloader** work in the installed app (needs the owner's OK to download `yt-dlp.exe`).
