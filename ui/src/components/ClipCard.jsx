import { useRef, useState } from 'react'
import { api, fmt } from '../api.js'
import TrimBar from './TrimBar.jsx'

const PLATFORMS = [['tiktok', 'TikTok'], ['shorts', 'Shorts'], ['reels', 'Reels']]

export default function ClipCard({ clip, onChange }) {
  const video = useRef(null)
  const [start, setStart] = useState(clip.start)
  const [end, setEnd] = useState(clip.end)
  const [now, setNow] = useState(clip.start)
  const [plat, setPlat] = useState('tiktok')
  const [text, setText] = useState(clip.platforms)
  const [error, setError] = useState('')
  const t0 = clip.preview_start // the preview file starts here in the original recording

  async function save(patch) {
    setError('')
    try { onChange(await api(`/clips/${clip.id}`, { method: 'PATCH', body: patch })) } catch (e) { setError(e.message) }
  }

  function seek(t) { if (video.current) video.current.currentTime = t - t0 }

  function play() {
    const v = video.current
    if (!v.paused) return v.pause()
    if (v.currentTime + t0 < start || v.currentTime + t0 >= end - 0.1) seek(start)
    v.play()
  }

  const p = text[plat] || { title: '', caption: '', hashtags: '' }
  const edit = (field, value) => setText({ ...text, [plat]: { ...p, [field]: value } })

  return (
    <article className={'card ' + clip.status}>
      <div className="video">
        <video ref={video} src={`/api/clips/${clip.id}/preview`} preload="metadata" playsInline
          onLoadedMetadata={() => seek(start)} onClick={play}
          onTimeUpdate={e => {
            const t = e.target.currentTime + t0
            setNow(t)
            if (t >= end && !e.target.paused) e.target.pause()
          }} />
        <button className="play" onClick={play} aria-label="Play or pause this clip">▶</button>
      </div>

      <TrimBar lo={clip.preview_start} hi={clip.preview_end} start={start} end={end} now={now}
        onMove={(s, e, which) => { setStart(s); setEnd(e); seek(which === 'start' ? s : Math.max(s, e - 1.5)) }}
        onCommit={(s, e) => save({ start: s, end: e })} />

      <div className="meta">
        <span className="score" title="Hype score">#{clip.rank} · {Math.round(clip.score)}</span>
        <span>at {fmt(start)} · {Math.round(end - start)}s</span>
      </div>
      <div className="badges">{clip.badges.map(b => <span key={b} className="badge">{b}</span>)}</div>
      {clip.reason && <p className="reason">{clip.reason}</p>}

      <div className="tabs" role="tablist">
        {PLATFORMS.map(([k, l]) => <button key={k} role="tab" aria-selected={plat === k}
          className={plat === k ? 'on' : ''} onClick={() => setPlat(k)}>{l}</button>)}
      </div>
      <label className="field">Title
        <input value={p.title} onChange={e => edit('title', e.target.value)} onBlur={() => save({ platforms: { [plat]: p } })} />
      </label>
      <label className="field">Caption
        <textarea rows="2" value={p.caption} onChange={e => edit('caption', e.target.value)} onBlur={() => save({ platforms: { [plat]: p } })} />
      </label>
      <label className="field">Hashtags
        <input value={p.hashtags} onChange={e => edit('hashtags', e.target.value)} onBlur={() => save({ platforms: { [plat]: p } })} />
      </label>

      {error && <p className="error" role="alert">{error}</p>}
      <div className="row">
        <button className={'btn' + (clip.status === 'approved' ? '' : ' ghost')} aria-pressed={clip.status === 'approved'}
          onClick={() => save({ status: clip.status === 'approved' ? 'new' : 'approved' })}>
          {clip.status === 'approved' ? '✓ Approved' : 'Approve'}</button>
        <button className="btn ghost" aria-pressed={clip.status === 'skipped'}
          onClick={() => save({ status: clip.status === 'skipped' ? 'new' : 'skipped' })}>
          {clip.status === 'skipped' ? 'Skipped (undo)' : 'Skip'}</button>
      </div>
    </article>
  )
}
