import { useRef } from 'react'
import { fmt } from '../api.js'

const MIN = 15, MAX = 30

// Two draggable handles over the preview's time range. The clip always stays 15-30 seconds long.
// Clicking or dragging anywhere else on the bar moves the play position (onSeek).
// Keyboard: focus a handle or the play position and use the arrow keys.
export default function TrimBar({ lo, hi, start, end, now, onMove, onCommit, onSeek }) {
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

  function scrub(ev) {
    if (ev.target !== bar.current && !ev.target.classList.contains('sel')) return // a handle: that's trimming
    const el = bar.current
    el.setPointerCapture(ev.pointerId)
    const at = m => { const r = el.getBoundingClientRect(); onSeek(lo + ((m.clientX - r.left) / r.width) * (hi - lo)) }
    const up = () => { el.removeEventListener('pointermove', at); el.removeEventListener('pointerup', up) }
    at(ev)
    el.addEventListener('pointermove', at)
    el.addEventListener('pointerup', up)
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
    <div className="trim" ref={bar} onPointerDown={scrub}>
      <div className="sel" style={{ left: pct(start), width: `calc(${pct(end)} - ${pct(start)})` }} />
      <div className="head" style={{ left: pct(Math.min(Math.max(now, lo), hi)) }} tabIndex="0" role="slider"
        aria-label="Play position" aria-valuemin={start} aria-valuemax={end} aria-valuenow={now} aria-valuetext={fmt(now)}
        onKeyDown={ev => {
          const d = { ArrowLeft: -1, ArrowRight: 1 }[ev.key]
          if (d) { ev.preventDefault(); onSeek(now + d) }
        }} />
      {[['start', start], ['end', end]].map(([which, t]) =>
        <div key={which} className="handle" style={{ left: pct(t) }} tabIndex="0" role="slider"
          aria-label={which === 'start' ? 'Clip start' : 'Clip end'} aria-valuemin={lo} aria-valuemax={hi}
          aria-valuenow={t} aria-valuetext={fmt(t)} onPointerDown={drag(which)} onKeyDown={key(which)} />)}
    </div>
  )
}
