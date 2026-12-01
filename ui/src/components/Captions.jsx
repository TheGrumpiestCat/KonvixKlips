// Live subtitle overlay. Uses exactly the captions the engine burns into the export, and the same size,
// position and colors (all measured on the 1080x1920 frame), so the preview matches the finished clip.
const SIZES = { S: 72, M: 90, L: 110 }
const CENTER_Y = 1290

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
