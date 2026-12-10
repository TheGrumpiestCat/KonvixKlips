import { NOTES, newer } from '../patchNotes.js'

// Everything new since the version this PC updated from, then every version's notes.
export default function PatchNotes({ settings }) {
  const from = settings.updated_from
  const shown = NOTES.filter(n => !newer(n.version, settings.version))
  const fresh = from ? shown.filter(n => newer(n.version, from)) : []
  const older = shown.filter(n => !fresh.includes(n))
  const list = items => items.map((n, i) => <section key={n.version} className="panel rise" style={{ '--i': i }}>
    <h2>Version {n.version}{n.version === settings.version && ' (you have this one)'}</h2>
    {[['Features', n.features], ['Bug fixes', n.fixes]].map(([head, items]) => items?.length > 0 && <div key={head}>
      <h3 className="notes-kind">{head}</h3>
      <ul className="notes">{items.map(t => <li key={t}>{t}</li>)}</ul>
    </div>)}
  </section>)

  return (
    <div className="patch-notes">
      <section className="panel">
        <h1>Patch notes</h1>
        <p className="muted">You have KonvixKlips {settings.version}.
          {fresh.length > 0 && ` You updated from ${from}, so here's everything new since then.`}</p>
      </section>
      {fresh.length > 0 && <><h2 className="notes-head">New since {from}</h2>{list(fresh)}</>}
      {older.length > 0 && <>{fresh.length > 0 && <h2 className="notes-head">Earlier versions</h2>}{list(older)}</>}
    </div>
  )
}
