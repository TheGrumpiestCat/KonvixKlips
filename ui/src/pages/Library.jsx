import { useEffect, useState } from 'react'
import { api } from '../api.js'
import ErrorMsg from '../components/ErrorMsg.jsx'

// Every exported clip that's still on disk, newest first: watch it, show it in File Explorer, or delete it.
export default function Library() {
  const [list, setList] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => { api('/library').then(setList, setError) }, [])

  async function remove(c) {
    if (!confirm(`Delete "${c.file}"?\n\nIt goes to the Recycle Bin, so you can still get it back from there.`)) return
    setError('')
    try {
      await api(`/library/${c.id}`, { method: 'DELETE' })
      setList(l => l.filter(x => x.id !== c.id))
    } catch (e) { setError(e) }
  }
  const show = c => api(`/library/${c.id}/show`, { method: 'POST' }).catch(setError)

  if (!list) return error ? <ErrorMsg error={error} step="Opening the library" /> : <p className="muted">Loading…</p>
  return (
    <div className="library">
      <section className="panel">
        <h1>Library</h1>
        <p className="muted">{list.length ? `${list.length} exported clip${list.length === 1 ? '' : 's'}.` :
          'No exported clips yet. Approve clips in a session and click Export, and they show up here.'} Clips
          deleted or moved in File Explorer don't show here.</p>
        <button className="btn ghost small" onClick={() => api('/open-export-folder', { method: 'POST' })}>Open export folder</button>
      </section>
      <ErrorMsg error={error} step="Library" />
      <div className="grid">
        {list.map(c => <article key={c.id} className="card">
          <video className="lib-video" src={`/api/library/${c.id}/video`} controls preload="metadata" playsInline />
          <p className="lib-name" title={c.file}><b>{c.file}</b></p>
          <p className="muted small">{new Date(c.made * 1000).toLocaleDateString()} · {Math.round(c.size / 1e6)} MB ·
            from <a className="link" href={'#/review/' + c.session_id}>{c.session}</a></p>
          <div className="row tight">
            <button className="btn small ghost" onClick={() => show(c)}>Show in folder</button>
            <button className="btn small ghost danger" onClick={() => remove(c)}>Delete</button>
          </div>
        </article>)}
      </div>
    </div>
  )
}
