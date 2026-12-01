import { useRef } from 'react'
import { fmt } from '../api.js'

const MIN = 15, MAX = 30

// Two draggable handles over the preview's time range. The clip always stays 15-30 seconds long.
// Keyboard: focus a handle and use the arrow keys (half a second per press).
export default function TrimBar({ lo, hi, start, end, now, onMove, onCommit }) {
  const bar = useRef(null)
  const pct = t => `${((t - lo) / (hi - lo)) * 100}%`

  function place(which, t) {
    let s = start, e = end
    if (which === 'start') s = Math.min(Math.max(t, lo, end - MAX), end - MIN)
    else e = Math.max(Math.min(t, hi, start + MAX), start + MIN)
    s = Math.round(s * 10) / 10; e = Math.round(e * 10) / 10
    onMove(s, e, which)
    return [s, e]
  }

  function drag(which) {
    return ev => {
      ev.preventDefault()
      const el = ev.currentTarget
      el.setPointerCapture(ev.pointerId)
      let last = [start, end]
      const move = m => {
        const r = bar.current.getBoundingClientRect()
        last = place(which, lo + ((m.clientX - r.left) / r.width) * (hi - lo))
      }
      const up = () => {
        el.removeEventListener('pointermove', move)
        el.removeEventListener('pointerup', up)
        onCommit(...last)
      }
      el.addEventListener('pointermove', move)
      el.addEventListener('pointerup', up)
    }
  }

  function key(which) {
    return ev => {
      const d = { ArrowLeft: -0.5, ArrowRight: 0.5 }[ev.key]
      if (!d) return
      ev.preventDefault()
      onCommit(...place(which, (which === 'start' ? start : end) + d))
    }
  }

  return (
    <div className="trim" ref={bar}>
      <div className="sel" style={{ left: pct(start), width: `calc(${pct(end)} - ${pct(start)})` }} />
      <div className="head" style={{ left: pct(Math.min(Math.max(now, lo), hi)) }} />
      {[['start', start], ['end', end]].map(([which, t]) =>
        <div key={which} className="handle" style={{ left: pct(t) }} tabIndex="0" role="slider"
          aria-label={which === 'start' ? 'Clip start' : 'Clip end'} aria-valuemin={lo} aria-valuemax={hi}
          aria-valuenow={t} aria-valuetext={fmt(t)} onPointerDown={drag(which)} onKeyDown={key(which)} />)}
    </div>
  )
}
