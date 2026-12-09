import { useCallback, useEffect, useState } from 'react'
import { api, fmt } from '../api.js'
import ClipCard from '../components/ClipCard.jsx'
import ErrorMsg, { CopyReport } from '../components/ErrorMsg.jsx'
import SubtitleStyle from '../components/SubtitleStyle.jsx'

const ACTIVE = ['queued', 'running']

export default function Review({ id, settings, setSettings }) {
  const [s, setS] = useState(null)
  const [clips, setClips] = useState(null)
  const [showAll, setShowAll] = useState(false)
  const [watermark, setWatermark] = useState(settings.watermark_on && settings.has_watermark)
  const [error, setError] = useState('')
  const [cheer, setCheer] = useState(false) // an export just finished

  const loadClips = useCallback(all =>
    api(`/sessions/${id}/clips?show_all=${all}`).then(setClips, e => setError(e)), [id])

  useEffect(() => { api(`/sessions/${id}`).then(setS, e => setError(e)) }, [id])

  // Live progress while scanning or exporting. Closing the tab doesn't stop it; reopening reconnects here.
  const active = s && ACTIVE.includes(s.status)
  useEffect(() => {
    if (!active) return
    const es = new EventSource(`/api/sessions/${id}/events`)
    es.onmessage = e => {
      const p = JSON.parse(e.data)
      setS(old => ({ ...old, ...p }))
      if (!ACTIVE.includes(p.status)) {
        es.close(); api(`/sessions/${id}`).then(setS)
        if (p.status === 'done' && p.job === 'export') { setCheer(true); loadClips(showAll) }
      }
    }
    return () => es.close()
  }, [id, active])

  useEffect(() => { if (s?.status === 'done') loadClips(showAll) }, [s?.status, showAll, loadClips])

  async function start(path, body) {
    setError('')
    try {
      await api(`/sessions/${id}/${path}`, { method: 'POST', body })
      setS(await api(`/sessions/${id}`))
    } catch (e) { setError(e) }
  }
  async function relink() {
    setError('')
    try {
      const { path } = await api('/pick', { method: 'POST', body: { kind: 'file' } })
      if (path) setS(await api(`/sessions/${id}/relink`, { method: 'POST', body: { path } }))
    } catch (e) { setError(e) }
  }
  const rerun = kind => { setClips(null); start('rerun', { kind }) }
  const exportNow = () => start('export', { watermark })

  if (!s) return error ? <ErrorMsg error={error} step="Opening a session" /> : <p className="muted">Loading…</p>
  const exporting = s.job === 'export'
  const m = /clip (\d+) of (\d+)/.exec(s.phase || '') // "Exporting clip 2 of 5"
  const dots = m && { at: Number(m[1]), of: Number(m[2]) }
  const approved = clips ? clips.clips.filter(c => c.status === 'approved').length : 0
  const labels = s.tracks.map(t => t.label)
  const canPickSpeaker = labels.includes('mic') && labels.includes('discord')
  const showClips = clips && (s.status === 'done' || exporting)

  return (
    <div className="review">
      <section className="panel">
        <a className="link" href="#">← New session</a>
        <h1>{s.name}</h1>
        <p className="muted">{s.game} · {fmt(s.duration)} long</p>
        {s.missing && <div className="errorbox" role="alert">
          <p>The recording isn't where it was. It may have been moved, renamed or deleted. Clips you've already
            watched still play, but new previews, scanning and exporting need the recording.</p>
          <button className="btn" onClick={relink}>Find the recording…</button>
        </div>}

        {active && <div className="progress-wrap">
          <p><b>{s.phase}</b> {Math.round(s.progress * 100)}%</p>
          {exporting && dots && <ul className="clip-dots" aria-hidden="true">
            {Array.from({ length: dots.of }, (_, k) => <li key={k} className={k < dots.at - 1 ? 'done' : k === dots.at - 1 ? 'now' : ''} />)}
          </ul>}
          <div className="progress" role="progressbar" aria-valuenow={Math.round(s.progress * 100)} aria-valuemin="0" aria-valuemax="100">
            <div style={{ width: `${s.progress * 100}%` }} />
          </div>
          <p className="muted">You can close this tab. It keeps going, and this page picks it back up when you return.</p>
          <button className="btn ghost" onClick={() => api(`/sessions/${id}/cancel`, { method: 'POST' })}>Cancel</button>
        </div>}

        {s.status === 'failed' && <div className="errorbox" role="alert">
          <p>{s.error}</p>
          <CopyReport text={s.error_report} />
          {exporting
            ? <button className="btn" onClick={exportNow}>Try the export again</button>
            : <button className="btn" onClick={() => rerun('scan')}>Scan again</button>}
        </div>}
        {['cancelled', 'interrupted'].includes(s.status) && <div className="errorbox">
          {exporting
            ? <><p>The export stopped before it finished. Clips already exported are saved.</p>
              <button className="btn" onClick={exportNow}>Export again</button></>
            : <><p>{s.status === 'cancelled' ? 'This scan was cancelled.' : 'This scan stopped because KonvixKlips was closed.'} Anything
              already done (audio, transcripts, kills found on screen) is saved and won't be redone.</p>
              <button className="btn" onClick={() => rerun('scan')}>{s.status === 'interrupted' ? 'Resume the scan' : 'Scan again'}</button></>}
        </div>}
      </section>

      {showClips && !!s.ai_fallback && <div className="banner" role="status">
        <p>{s.ai_fallback === 1 ? '1 moment' : `${s.ai_fallback} moments`} couldn't be judged by Gemini (no key,
          today's free limit used up, or Google was too busy or slow), so {s.ai_fallback === 1 ? 'it is' : 'they are'} scored
          on loudness and keywords only.</p>
        <button className="btn small" onClick={() => rerun('ai')} disabled={active}>Re-run the AI step</button>
      </div>}
      {showClips && s.speech_note && <div className="banner" role="status"><p>{s.speech_note}</p></div>}

      {cheer && <section className="panel celebrate" role="status">
        <span className="tick">✓{Array.from({ length: 10 }, (_, k) => <i key={k} style={{ '--a': `${k * 36}deg` }} />)}</span>
        <h2>{approved === 1 ? 'Your clip is' : `${approved} clips are`} ready!</h2>
        <p className="muted">They're in your export folder and in the Library.</p>
        <div className="row tight">
          <a className="btn" href="#/library">See them in the Library</a>
          <button className="btn ghost" onClick={() => api('/open-export-folder', { method: 'POST' })}>Open export folder</button>
          <button className="btn ghost" onClick={() => setCheer(false)}>Close</button>
        </div>
      </section>}

      <ErrorMsg error={error} step="Reviewing clips" />

      {showClips && <>
        <div className="toolbar panel">
          <span>{clips.total} moment{clips.total === 1 ? '' : 's'} found · {approved} approved</span>
          <SubtitleStyle settings={settings} setSettings={setSettings} compact />
          <label className="check">
            <input type="checkbox" checked={watermark} disabled={!settings.has_watermark}
              onChange={e => setWatermark(e.target.checked)} />
            Watermark{!settings.has_watermark && ' (upload one in Settings)'}
          </label>
          <button className="btn" disabled={!approved || active || s.missing} onClick={exportNow}>
            Export {approved} approved clip{approved === 1 ? '' : 's'}</button>
          <button className="btn ghost small" onClick={() => api('/open-export-folder', { method: 'POST' })}>Open export folder</button>
        </div>
        {clips.total === 0 && <p className="panel">No moments stood out. Start a new session with the slider closer to
          “Catch everything”.</p>}
        <div className="grid">
          {clips.clips.map((c, i) => <ClipCard key={c.id} index={i} clip={c} settings={settings} watermark={watermark}
            canPickSpeaker={canPickSpeaker}
            onChange={nc => setClips(cs => ({ ...cs, clips: cs.clips.map(x => (x.id === nc.id ? nc : x)) }))} />)}
        </div>
        {!showAll && clips.total > clips.clips.length &&
          <button className="btn ghost wide" onClick={() => setShowAll(true)}>Show {clips.total - clips.clips.length} more</button>}
      </>}
    </div>
  )
}
