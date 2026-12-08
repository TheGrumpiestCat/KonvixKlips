// Live subtitle overlay. Uses exactly the captions the engine burns into the export, and the same size,
// position and colors (all measured on the 1080x1920 frame), so the preview matches the finished clip.
const SIZES = { S: 72, M: 90, L: 110 }
const CENTER_Y = 1290
// Same numbers as subtitles.FRAMES in the engine: gameplay height on the 1080x1920 frame (null = fit the width)
// and where the middle of the title goes.
export const FRAMES = { fit: [null, 520], bigger: [1440, 120], full: [1920, 300], split: [null, 150] }
// Split: the whole game in a band at the top, a 2x close-up of the middle below (subtitles.SPLIT).
export const SPLIT = { top: 300, top_h: 608, zoom_y: 908, zoom_h: 1012, zoom: 2 }
const TITLE_PX = 80

// The clip's title at the top, the whole time. The engine sends it without emoji, plain and censored.
export function TitleOverlay({ title, frame, censor }) {
  const text = title && (censor ? title.censored : title.plain)
  if (!text) return null
  return (
    <div className="captions" style={{ top: `${((FRAMES[frame] || FRAMES.fit)[1] / 1920) * 100}%`, '--px': TITLE_PX }}
      aria-hidden="true">{text}</div>
  )
}

export default function Captions({ captions, t, start, end, color, size, censor }) {
  if (!captions || t < start || t >= end) return null
  const cap = captions.find(c => c.s <= t && t < c.e)
  if (!cap) return null
  let hi = 0
  cap.words.forEach((w, i) => { if ((i === 0 ? cap.s : w.s) <= t) hi = i })
  const px = SIZES[size] || SIZES.M
  return (
    <div className="captions" style={{ top: `${(CENTER_Y / 1920) * 100}%`, '--px': px }} aria-live="off">
      {cap.words.map((w, i) => <span key={i} style={i === hi ? { color } : null}>{censor ? w.c : w.w} </span>)}
    </div>
  )
}
