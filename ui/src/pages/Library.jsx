import { useEffect, useState } from 'react'
import { api, fmt } from '../api.js'
import ErrorMsg from '../components/ErrorMsg.jsx'

const size = n => n >= 1e9 ? `${(n / 1e9).toFixed(1)} GB` : `${Math.max(1, Math.round(n / 1e6))} MB`
const day = t => new Date(t * 1000).toLocaleDateString()

// Exported clips (watch, show in folder, delete), recordings with a session, and downloads not scanned yet.
// Opening this page also removes sessions whose recording was moved or deleted.
export default function Library() {
  const [lib, setLib] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => { api('/library').then(setLib, setError) }, [])

  async function remove(c) {
    if (!confirm(`Delete "${c.file}"?\n\nIt goes to the Recycle Bin, so you can still get it back from there.`)) return
    setError('')
    try {
      await api(`/library/${c.id}`, { method: 'DELETE' })
      setLib(l => ({ ...l, clips: l.clips.filter(x => x.id !== c.id) }))
    } catch (e) { setError(e) }
  }
  const post = (path, body) => api(path, { method: 'POST', body }).catch(setError)
  function scan(name) {  // the New session form on the home page picks this up
    sessionStorage.setItem('scanDownload', name)
    location.replace('#')
  }

  // buttons, not #links: the address bar's # picks the page
  const jump = id => document.getElementById(id).scrollIntoView({ behavior: 'smooth' })

  if (!lib) return error ? <ErrorMsg error={error} step="Opening the library" /> : <p className="muted">Loading…</p>
  const { clips, recordings, downloads } = lib
  return (
    <div className="library">
      <section className="panel">
        <h1>Library</h1>
        <p className="muted">Recordings that were moved or deleted are removed from here (with their found moments and
          previews) to save space. Clips you exported always stay.</p>
        <div className="row tight">
          <button className="btn ghost small" onClick={() => jump('lib-clips')}>Exported clips ({clips.length})</button>
          <button className="btn ghost small" onClick={() => jump('lib-recordings')}>
            Recordings ({recordings.length + downloads.length})</button>
          <button className="btn ghost small" onClick={() => post('/open-export-folder')}>Open export folder</button>
        </div>
      </section>
      <ErrorMsg error={error} step="Library" />

      <h2 className="lib-head" id="lib-clips">Exported clips</h2>
      {!clips.length && <p className="panel muted">No exported clips yet. Approve clips in a session and click Export,
        and they show up here.</p>}
      <div className="grid">
        {clips.map((c, i) => <article key={c.id} className="card rise" style={{ '--i': i }}>
          <video className="lib-video" src={`/api/library/${c.id}/video`} controls preload="metadata" playsInline />
          <p className="lib-name" title={c.file}><b>{c.file}</b></p>
          <p className="muted small">{day(c.made)} · {size(c.size)}
            {c.session && <> · from <a className="link" href={'#/review/' + c.session_id}>{c.session}</a></>}</p>
          <div className="row tight">
            <button className="btn small ghost" onClick={() => post(`/library/${c.id}/show`)}>Show in folder</button>
            <button className="btn small ghost danger" onClick={() => remove(c)}>Delete</button>
          </div>
        </article>)}
      </div>

      <h2 className="lib-head" id="lib-recordings">Recordings</h2>
      {!recordings.length && !downloads.length && <p className="panel muted">No recordings yet. Start a new session
        on the Sessions page.</p>}
      {downloads.length > 0 && <section className="panel rise">
        <h3>Downloaded, not scanned yet</h3>
        <ul className="rec-list">
          {downloads.map(d => <li key={d.name}>
            <b title={d.name}>{d.name}</b>
            <span className="muted">{day(d.made)} · {size(d.size)}</span>
            <span className="row tight">
              <button className="btn small" onClick={() => scan(d.name)}>Scan it</button>
              <button className="btn small ghost" onClick={() => post('/library/downloads/show', { name: d.name })}>
                Show in folder</button>
            </span>
          </li>)}
        </ul>
      </section>}
      {recordings.length > 0 && <section className="panel rise">
        <h3>Scanned</h3>
        <ul className="rec-list">
          {recordings.map(r => <li key={r.id}>
            <a className="link" href={'#/review/' + r.id} title={r.name}><b>{r.name}</b></a>
            <span className="muted">{r.game} · {r.created.slice(0, 10)} · {fmt(r.duration)} long
              {r.size !== null ? ` · ${size(r.size)}` : ' · drive not connected'} · {r.exported} exported</span>
            {r.size !== null && <span className="row tight">
              <button className="btn small ghost" onClick={() => post(`/library/recordings/${r.id}/show`)}>
                Show in folder</button>
            </span>}
          </li>)}
        </ul>
      </section>}
    </div>
  )
}
