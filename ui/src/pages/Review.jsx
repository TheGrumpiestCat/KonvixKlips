import { useCallback, useEffect, useState } from 'react'
import { api, fmt } from '../api.js'
import ClipCard from '../components/ClipCard.jsx'

const ACTIVE = ['queued', 'running']

export default function Review({ id }) {
  const [s, setS] = useState(null)
  const [clips, setClips] = useState(null)
  const [showAll, setShowAll] = useState(false)
  const [error, setError] = useState('')

  const loadClips = useCallback(all =>
    api(`/sessions/${id}/clips?show_all=${all}`).then(setClips, e => setError(e.message)), [id])

  useEffect(() => { api(`/sessions/${id}`).then(setS, e => setError(e.message)) }, [id])

  // Live progress while scanning. Closing the tab doesn't stop the scan; reopening reconnects here.
  const active = s && ACTIVE.includes(s.status)
  useEffect(() => {
    if (!active) return
    const es = new EventSource(`/api/sessions/${id}/events`)
    es.onmessage = e => {
      const p = JSON.parse(e.data)
      setS(old => ({ ...old, ...p }))
      if (!ACTIVE.includes(p.status)) { es.close(); api(`/sessions/${id}`).then(setS) }
    }
    return () => es.close()
  }, [id, active])

  useEffect(() => { if (s?.status === 'done') loadClips(showAll) }, [s?.status, showAll, loadClips])

  async function rerun(kind) {
    setError(''); setClips(null)
    try {
      await api(`/sessions/${id}/rerun`, { method: 'POST', body: { kind } })
      setS(await api(`/sessions/${id}`))
    } catch (e) { setError(e.message) }
  }

  if (!s) return error ? <p className="error">{error}</p> : <p className="muted">Loading…</p>
  const approved = clips ? clips.clips.filter(c => c.status === 'approved').length : 0

  return (
    <div className="review">
      <section className="panel">
        <a className="link" href="#">← New session</a>
        <h1>{s.name}</h1>
        <p className="muted">{s.game} · {fmt(s.duration)} long</p>

        {active && <div className="progress-wrap">
          <p><b>{s.phase}</b> {Math.round(s.progress * 100)}%</p>
          <div className="progress" role="progressbar" aria-valuenow={Math.round(s.progress * 100)} aria-valuemin="0" aria-valuemax="100">
            <div style={{ width: `${s.progress * 100}%` }} />
          </div>
          <p className="muted">You can close this tab. The scan keeps going, and this page picks it back up when you return.</p>
          <button className="btn ghost" onClick={() => api(`/sessions/${id}/cancel`, { method: 'POST' })}>Cancel scan</button>
        </div>}

        {s.status === 'failed' && <div className="errorbox" role="alert">
          <p>{s.error}</p>
          <button className="btn" onClick={() => rerun('scan')}>Scan again</button>
        </div>}
        {['cancelled', 'interrupted'].includes(s.status) && <div className="errorbox">
          <p>{s.status === 'cancelled' ? 'This scan was cancelled.' : 'This scan stopped because KonvixKlips was closed.'} Anything
            already done (audio, transcripts) is saved, so scanning again is quicker.</p>
          <button className="btn" onClick={() => rerun('scan')}>Scan again</button>
        </div>}
      </section>

      {s.status === 'done' && !!s.ai_fallback && <div className="banner" role="status">
        <p>Gemini wasn't available (no key, a bad key, or today's free limit is used up), so these picks are less smart:
          they're based on loudness and keywords only.</p>
        <button className="btn small" onClick={() => rerun('ai')}>Re-run the AI step</button>
      </div>}

      {s.status === 'done' && s.speech_note && <div className="banner" role="status"><p>{s.speech_note}</p></div>}

      {error && <p className="error" role="alert">{error}</p>}

      {s.status === 'done' && clips && <>
        <div className="toolbar">
          <span>{clips.total} moment{clips.total === 1 ? '' : 's'} found · {approved} approved</span>
        </div>
        {clips.total === 0 && <p className="panel">No moments stood out. Start a new session with the slider closer to
          “Catch everything”.</p>}
        <div className="grid">
          {clips.clips.map(c => <ClipCard key={c.id} clip={c}
            onChange={nc => setClips(cs => ({ ...cs, clips: cs.clips.map(x => (x.id === nc.id ? nc : x)) }))} />)}
        </div>
        {!showAll && clips.total > clips.clips.length &&
          <button className="btn ghost wide" onClick={() => setShowAll(true)}>Show {clips.total - clips.clips.length} more</button>}
      </>}
    </div>
  )
}
