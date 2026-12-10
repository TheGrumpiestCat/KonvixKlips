// What changed in each version, newest first. Add an entry for every release (README "Making a release"):
// new things go in features, things that were broken and now work go in fixes (either may be left out).
// Versions newer than the running app are hidden, so the next version's notes can be written early.
export const NOTES = [
  {
    version: '1.0.5',
    features: [
      'Checks for updates every time you open the app, instead of once a day, so new versions reach you sooner.',
      'The version number now shows at the top right of the page.',
      'Quitting KonvixKlips (or updating it) closes its browser tab too.',
      'Patch notes are split into Features and Bug fixes.',
    ],
    fixes: [
      'While an update downloads, the banner says so, instead of showing a button that downloads the installer by hand.',
      'Export, preview and audio errors show a plain message instead of technical text and folder paths (the details are still in "Copy error report").',
    ],
  },
  {
    version: '1.0.4',
    features: [
      'New Patch notes tab: see what changed in each version, and everything that\'s new since the version you updated from.',
      'The Library now has two parts: Exported clips, and Recordings (scanned recordings plus downloaded videos you haven\'t scanned yet, with a Scan it button).',
      'Recordings that were moved or deleted are removed from the Library with their leftovers, to save space. Exported clips always stay.',
      'A short loading screen with the KonvixKlips logo when the app opens.',
      'For Honor is now in the game list.',
      'Plays nicer with games: scans and exports step aside when your PC is busy, and still run at full speed when it isn\'t.',
      'Speech recognition uses your CPU\'s real cores, which is a little faster and leaves more room for everything else.',
      'Tighter security: the page only loads its own files, can\'t be embedded by other websites, and the app\'s developer pages are switched off.',
      'Smooth animations all over: pages fade in, clips slide in, and exporting shows each clip filling in, with a finish screen when they\'re ready.',
    ],
    fixes: [
      'The "Choose a recording" window is sharp on high-resolution screens instead of blurry.',
    ],
  },
  {
    version: '1.0.3',
    features: [
      'New Library tab: watch every clip you exported, open its folder in File Explorer, or delete it (it goes to the Recycle Bin).',
      'Click or drag anywhere on a clip\'s timeline to jump to that part.',
      'Volume slider on each clip (0-200%), for the preview and the exported clip.',
      'The clip\'s title can be shown on the video, in the subtitle style ("Title on video").',
      'Gameplay size: Fit, Bigger or Full screen, so the game fills more of the phone.',
      'Split screen: the whole game at the top and a close-up of the middle below, so nothing is cut off.',
      'No more black window: KonvixKlips runs as an orange K by the clock. Click it to open the page, right-click to quit.',
    ],
    fixes: [
      'Uses less memory while it sits in the background.',
      'Preview subtitles are now exactly the same size as in the exported clip.',
      'Updates clean up old files and never install an older version over a newer one.',
    ],
  },
  {
    version: '1.0.1',
    features: [
      'New app icon.',
      'Automatic updates: new versions download in the background and install the next time KonvixKlips starts.',
      'Edit subtitles: fix misheard words or remove lines on any clip.',
    ],
  },
  {
    version: '1.0.0',
    features: [
      'First release: finds the best moments in your recordings from shouting, talking and game sound.',
      'Gemini judges each moment and writes titles, captions and hashtags for TikTok, Shorts and Reels.',
      'Preview, trim and approve clips, then export them as vertical videos with live subtitles and your watermark.',
      'Paste a link to your own Twitch or YouTube video to download it.',
      'Reads kills and round wins on screen in Rainbow Six Siege.',
    ],
  },
]

const nums = v => v.split('.').map(Number)
// a > b for "1.0.10"-style versions
export const newer = (a, b) => {
  const x = nums(a), y = nums(b)
  for (let i = 0; i < 3; i++) if (x[i] !== y[i]) return x[i] > y[i]
  return false
}
