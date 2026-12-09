import { useEffect, useRef, useState } from 'react'
import ErrorMsg from './ErrorMsg.jsx'
import { api, fmt } from '../api.js'
import Captions, { FRAMES, SPLIT, TitleOverlay } from './Captions.jsx'
import TrimBar from './TrimBar.jsx'

const PLATFORMS = [['tiktok', 'TikTok'], ['shorts', 'Shorts'], ['reels', 'Reels']]
const SPEAKERS = [['everyone', 'Everyone'], ['mic', 'Mic only'], ['discord', 'Discord only']]

// One clip: a 9:16 preview laid out like the export (blurred background, gameplay in the middle,
// live subtitles, watermark), trim handles, titles, and approve/skip.
export default function ClipCard({ clip, onChange, settings, watermark, canPickSpeaker, index = 0 }) {
  const fg = useRef(null)
  const bg = useRef(null)
  const zoom = useRef(null) // split screen's close-up
  const copies = () => [bg.current, zoom.current].filter(Boolean) // muted copies that follow the main video
  const [start, setStart] = useState(clip.start)
  const [end, setEnd] = useState(clip.end)
  const [now, setNow] = useState(clip.start)
  const [captions, setCaptions] = useState(null)
  const [plat, setPlat] = useState('tiktok')
  const [text, setText] = useState(clip.platforms)
  const [copied, setCopied] = useState('')
  const [error, setError] = useState('')
  const [editing, setEditing] = useState(false)
  const [volume, setVolume] = useState(clip.volume)
  const audio = useRef(null) // the preview's sound goes through a gain node so it can go above 100%, like the export
  const t0 = clip.preview_start // the preview file starts here in the original recording
  const endRef = useRef(end)
  endRef.current = end // the play loop reads this, so dragging the end handle while playing takes effect

  const loadCaptions = () => api(`/clips/${clip.id}/subtitles`).then(r => setCaptions(r.captions), e => setError(e))
  useEffect(() => { setCaptions(null); loadCaptions() }, [clip.id, clip.speaker])

  useEffect(() => () => audio.current?.ctx.close(), [])

  function setGain(v) {
    setVolume(v)
    if (audio.current) audio.current.gain.gain.value = v
  }

  async function fixSubtitle(patch) {
    await save(patch)
    loadCaptions()
  }

  async function save(patch) {
    setError('')
    try { onChange(await api(`/clips/${clip.id}`, { method: 'PATCH', body: patch })) } catch (e) { setError(e) }
  }

  function seek(t) {
    for (const v of [fg.current, ...copies()]) if (v) v.currentTime = t - t0
    setNow(t)
  }

  // Smooth subtitle timing: follow the video every frame while it plays (timeupdate only fires ~4x a second).
  function tick() {
    const v = fg.current
    if (!v || v.paused) return
    const t = v.currentTime + t0
    if (t >= endRef.current) { v.pause(); copies().forEach(c => c.pause()); return }
    for (const c of copies()) if (Math.abs(c.currentTime - v.currentTime) > 0.3) c.currentTime = v.currentTime
    setNow(old => (Math.abs(t - old) < 1 / 30 ? old : t)) // the video is 30 fps; skip redraws a 144 Hz screen would add
    requestAnimationFrame(tick)
  }

  function play() {
    const v = fg.current
    if (!v.paused) { v.pause(); copies().forEach(c => c.pause()); return }
    if (v.currentTime + t0 < start || v.currentTime + t0 >= end - 0.1) seek(start)
    if (!audio.current) {  // made on the first click: browsers only allow sound after one
      const ctx = new AudioContext()
      const gain = ctx.createGain()
      ctx.createMediaElementSource(v).connect(gain).connect(ctx.destination)
      audio.current = { ctx, gain }
    }
    audio.current.gain.gain.value = volume
    audio.current.ctx.resume()
    v.play().then(() => { copies().forEach(c => c.play()); requestAnimationFrame(tick) })
  }

  async function copy(p) {
    const d = text[p] || {}
    await navigator.clipboard.writeText([d.caption, d.hashtags].filter(Boolean).join('\n\n'))
    setCopied(p); setTimeout(() => setCopied(''), 1500)
  }

  const p = text[plat] || { title: '', caption: '', hashtags: '' }
  const edit = (field, value) => setText({ ...text, [plat]: { ...p, [field]: value } })
  const src = `/api/clips/${clip.id}/preview`
  const wm = watermark && settings.has_watermark
  const layout = settings.split ? 'split' : settings.frame // same as settings.layout in the engine
  const split = layout === 'split'
  const gh = (FRAMES[layout] || FRAMES.fit)[0] // gameplay height on the 1080x1920 frame; null = fit the width

  return (
    <article className={'card rise ' + clip.status} style={{ '--i': index }}>
      <div className="frame" onClick={play}>
        <video ref={bg} src={src} muted playsInline preload="metadata" className="bg" aria-hidden="true" tabIndex="-1" />
        <video ref={fg} src={src} playsInline preload="metadata" className="fg" style={split ? {
            top: `${(SPLIT.top / 1920) * 100}%`, height: `${(SPLIT.top_h / 1920) * 100}%` } : gh ? {
            top: `${((1920 - gh) / 2 / 1920) * 100}%`, height: `${(gh / 1920) * 100}%`, objectFit: 'cover' } : null}
          onLoadedMetadata={() => seek(start)} onPause={() => copies().forEach(c => c.pause())} />
        {split && <div className="zoom" style={{ top: `${(SPLIT.zoom_y / 1920) * 100}%`, height: `${(SPLIT.zoom_h / 1920) * 100}%` }}>
          <video ref={zoom} src={src} muted playsInline preload="metadata" aria-hidden="true" tabIndex="-1"
            style={{ width: `${SPLIT.zoom * 100}%`, left: `${-(SPLIT.zoom - 1) * 50}%` }}
            onLoadedMetadata={e => { e.target.currentTime = fg.current?.currentTime || 0 }} />
        </div>}
        {settings.show_title && <TitleOverlay title={clip.title_on_video} frame={layout} censor={settings.censor} />}
        <Captions captions={captions} t={now} start={start} end={end} color={settings.sub_color}
          size={settings.sub_size} censor={settings.censor} />
        {wm && <img className={'wm ' + settings.watermark_corner} src={`/api/watermark?v=${settings.wm_version || 0}`} alt=""
          style={{ width: `${settings.watermark_size}%`, opacity: settings.watermark_opacity / 100 }} />}
        <button className="play" onClick={e => { e.stopPropagation(); play() }} aria-label="Play or pause this clip">▶</button>
      </div>
      {!captions && !error && <p className="muted small">Loading subtitles…</p>}

      <TrimBar lo={clip.preview_start} hi={clip.preview_end} start={start} end={end} now={now}
        onMove={(s, e, which) => { setStart(s); setEnd(e); seek(which === 'start' ? s : Math.max(s, e - 1.5)) }}
        onCommit={(s, e) => save({ start: s, end: e })} onSeek={t => seek(Math.min(Math.max(t, start), end - 0.1))} />

      {captions && <button className="btn small ghost" aria-expanded={editing} onClick={() => setEditing(!editing)}>
        {editing ? 'Done editing subtitles' : 'Edit subtitles'}</button>}
      {editing && captions && <div className="sub-edit">
        <p className="muted small">Fix a line and click outside it. Clear a line to remove it.</p>
        {captions.filter(c => c.e > start && c.s < end).map(c => {
          const text = c.words.map(w => w.w).join(' ')
          return <label key={c.key + text} className="sub-line">
            <span className="muted">{fmt(c.s)}</span>
            <input defaultValue={text} onFocus={() => seek(c.s)} aria-label={`Subtitle at ${fmt(c.s)}`}
              onKeyDown={e => e.key === 'Enter' && e.target.blur()}
              onBlur={e => e.target.value.trim() !== text && fixSubtitle({ subtitle: { key: c.key, text: e.target.value } })} />
          </label>
        })}
        {captions.some(c => c.edited) && <button className="btn small ghost"
          onClick={() => fixSubtitle({ subtitle_reset: true })}>Undo all my subtitle fixes</button>}
      </div>}

      <div className="meta">
        <span className="score" title="Hype score">#{clip.rank} · {Math.round(clip.score)}</span>
        <span>at {fmt(start)} · {Math.round(end - start)}s</span>
      </div>
      <div className="badges">{clip.badges.map(b => <span key={b} className="badge">{b}</span>)}</div>
      {clip.reason && <p className="reason">{clip.reason}</p>}
      <p className="judged">{clip.judged_by === 'gemini' ? '✓ Judged by Gemini'
        : '⚠ Keywords only (Gemini was unavailable for this one)'}</p>

      <label className="field">Volume {Math.round(volume * 100)}%
        <input type="range" min="0" max="2" step="0.05" value={volume} onChange={e => setGain(Number(e.target.value))}
          onPointerUp={() => save({ volume })} onKeyUp={() => save({ volume })} />
      </label>

      {canPickSpeaker && <label className="field">Subtitles from
        <select value={clip.speaker} onChange={e => save({ speaker: e.target.value })}>
          {SPEAKERS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </select>
      </label>}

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

      {clip.exported && <div className="exported">
        <p>✓ Exported as <b>{clip.exported}</b></p>
        <div className="row tight">
          {PLATFORMS.map(([k, l]) => <button key={k} className="btn small ghost" onClick={() => copy(k)}>
            {copied === k ? 'Copied!' : `Copy ${l} caption`}</button>)}
        </div>
      </div>}

      <ErrorMsg error={error} step="Editing a clip" />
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
