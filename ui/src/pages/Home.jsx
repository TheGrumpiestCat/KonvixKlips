import { useEffect, useState } from 'react'
import { api, fmt } from '../api.js'
import ErrorMsg, { CopyReport } from '../components/ErrorMsg.jsx'
import SettingsPanel from '../components/SettingsPanel.jsx'

const GAMES = ['Fortnite', 'Warzone', 'Apex', 'Rainbow Six Siege', 'For Honor', 'Other']
const LABELS = [['mic', 'Mic (you)'], ['discord', 'Discord (friends)'], ['game', 'Game sound'],
  ['mixed', 'Everything mixed together'], ['none', "Don't use"]]

function guessLabel(t) {
  const n = t.title.toLowerCase()
  return n.includes('mic') ? 'mic' : n.includes('discord') ? 'discord' : 'game'
}

export default function Home({ settings, setSettings }) {
  return (
    <div className="home">
      <div>
        <NewSession />
        <Sessions />
      </div>
      <SettingsPanel settings={settings} setSettings={setSettings} />
    </div>
  )
}

function NewSession() {
  const [step, setStep] = useState(1)
  const [info, setInfo] = useState(null)
  const [game, setGame] = useState('')
  const [labels, setLabels] = useState({})
  const [sens, setSens] = useState(50)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function choose() {
    setError('')
    try {
      const { path } = await api('/pick', { method: 'POST', body: { kind: 'file' } })
      if (path) await load(path)
    } catch (e) { setError(e) }
  }

  // "Scan it" in the Library hands over a downloaded video's file name
  useEffect(() => {
    const name = sessionStorage.getItem('scanDownload')
    if (name) { sessionStorage.removeItem('scanDownload'); load({ download: name }) }
  }, [])

  async function load(path) {  // a full path, or {download: file name}
    setBusy(true); setError('')
    try {
      const i = await api('/probe', { method: 'POST', body: typeof path === 'string' ? { path } : path })
      setInfo(i)
      setLabels(Object.fromEntries(i.tracks.map(t => [t.index, i.tracks.length === 1 ? 'mixed' : guessLabel(t)])))
    } catch (e) { setError(e) }
    setBusy(false)
  }

  async function start() {
    setBusy(true); setError('')
    try {
      const { id } = await api('/sessions', { method: 'POST', body: { path: info.path, game, labels, sensitivity: sens } })
      location.replace('#/review/' + id)
    } catch (e) { setError(e); setBusy(false) }
  }

  const used = Object.values(labels).filter(l => l !== 'none').length
  const canNext = { 1: !!info && info.tracks.length > 0, 2: !!game, 3: used > 0 }[step]

  return (
    <section className="panel">
      <h1>New session</h1>
      <ol className="stepper">
        {['Recording', 'Game', 'Audio tracks', 'Options'].map((s, i) =>
          <li key={s} className={step === i + 1 ? 'on' : step > i + 1 ? 'done' : ''}>{s}</li>)}
      </ol>

      <div className="step-body" key={step}>
      {step === 1 && <>
        <button className="btn big" onClick={choose} disabled={busy}>{busy ? 'Reading…' : 'Choose a recording…'}</button>
        <p className="note">Use your own recordings. KonvixKlips only reads the file where it is; it never copies it.</p>
        <LinkDownload onDone={load} disabled={busy} />
        {info && <div className="fileinfo">
          <b>{info.name}</b>
          <span>{fmt(info.duration)} long · {info.width}×{info.height} · {info.fps} fps · {info.tracks.length} audio track{info.tracks.length === 1 ? '' : 's'}</span>
          {info.tracks.length === 0 && <span className="error">This recording has no audio, so there's nothing to scan.</span>}
        </div>}
      </>}

      {step === 2 && <div className="choices">
        {GAMES.map(g => <button key={g} className={'choice' + (game === g ? ' on' : '')} aria-pressed={game === g}
          onClick={() => setGame(g)}>{g}</button>)}
      </div>}

      {step === 3 && <>
        {info.tracks.length === 1
          ? <p>This recording has one audio track, so KonvixKlips will treat it as game, mic and Discord all at once.</p>
          : <p>Tell KonvixKlips what each audio track is. Shouting on Mic and Discord counts as a reaction; spikes in
            Game sound count as action.</p>}
        {info.tracks.length > 1 && info.tracks.map(t =>
          <label key={t.index} className="field track">
            <span>{t.title} <small className="muted">({t.channels} ch, {t.codec})</small></span>
            <select value={labels[t.index]} onChange={e => setLabels({ ...labels, [t.index]: e.target.value })}>
              {LABELS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          </label>)}
        {used === 0 && <p className="error">Pick at least one track to use.</p>}
      </>}

      {step === 4 && <>
        <label className="field">How picky should it be?
          <input type="range" min="0" max="100" step="5" value={sens} onChange={e => setSens(Number(e.target.value))} />
        </label>
        <div className="scale"><span>Only the best</span><span>Balanced</span><span>Catch everything</span></div>
        <p className="muted">Scanning runs in the background. You can close this tab and come back later.</p>
      </>}
      </div>

      <ErrorMsg error={error} step="Starting a new session" />
      <div className="row">
        {step > 1 && <button className="btn ghost" onClick={() => setStep(step - 1)} disabled={busy}>Back</button>}
        {step < 4
          ? <button className="btn" disabled={!canNext} onClick={() => setStep(step + 1)}>Next</button>
          : <button className="btn big" disabled={busy} onClick={start}>Start scan</button>}
      </div>
    </section>
  )
}

function LinkDownload({ onDone, disabled }) {
  const [url, setUrl] = useState('')
  const [d, setD] = useState({ status: 'idle' })
  const [msg, setMsg] = useState('')
  const [updating, setUpdating] = useState(false)

  // Picks a running download back up if the tab was closed and reopened.
  useEffect(() => { api('/download').then(s => s.status === 'running' && setD(s), () => {}) }, [])

  useEffect(() => {
    if (d.status !== 'running') return
    const t = setInterval(async () => {
      const s = await api('/download').catch(() => null)
      if (!s) return
      setD(s)
      if (s.status === 'done') onDone(s.path)
    }, 1000)
    return () => clearInterval(t)
  }, [d.status])

  async function go() {
    setMsg('')
    try { setD(await api('/download', { method: 'POST', body: { url } })) } catch (e) { setMsg(e) }
  }

  async function update() {
    setUpdating(true); setMsg('')
    try { const r = await api('/download/update', { method: 'POST' }); setMsg(`Downloader updated (${r.version}). Try again.`) }
    catch (e) { setMsg(e) }
    setUpdating(false)
  }

  const running = d.status === 'running'
  return (
    <div className="link-box">
      <label className="field">…or paste a link to your own Twitch or YouTube video
        <div className="row tight">
          <input type="url" value={url} placeholder="https://www.youtube.com/watch?v=…" disabled={running}
            onChange={e => setUrl(e.target.value)} onKeyDown={e => e.key === 'Enter' && url && go()} />
          {running
            ? <button className="btn ghost" onClick={() => api('/download/cancel', { method: 'POST' }).then(setD)}>Cancel</button>
            : <button className="btn" onClick={go} disabled={!url.trim() || disabled}>Download</button>}
        </div>
      </label>
      <p className="note">Only download videos you made. The file is saved in your export folder's Downloads folder.</p>
      {running && <div className="progress-wrap">
        <p><b>{d.phase}</b> {Math.round(d.progress * 100)}%</p>
        <div className="progress" role="progressbar" aria-valuenow={Math.round(d.progress * 100)} aria-valuemin="0" aria-valuemax="100">
          <div style={{ width: `${d.progress * 100}%` }} /></div>
      </div>}
      {d.status === 'done' && <p className="note">Downloaded. Check the details below, then click Next.</p>}
      {d.status === 'cancelled' && <p className="note">Download cancelled.</p>}
      {d.status === 'failed' && <div className="error-box" role="alert">
        <p className="error">{d.error}</p>
        <div className="row tight">
          <button className="btn small" onClick={go}>Try again</button>
          {d.can_update && <button className="btn small ghost" onClick={update} disabled={updating}>
            {updating ? 'Updating…' : 'Update downloader'}</button>}
          <CopyReport text={d.report} />
        </div>
      </div>}
      {typeof msg === 'string' ? msg && <p className="note" role="status">{msg}</p> : <ErrorMsg error={msg} step="Downloading a link" />}
    </div>
  )
}

const STATUS = { queued: 'Waiting', running: 'Scanning…', done: 'Ready', failed: 'Failed', cancelled: 'Cancelled',
  interrupted: 'Interrupted' }

function Sessions() {
  const [list, setList] = useState([])
  const [temp, setTemp] = useState(null)
  const [cleaning, setCleaning] = useState(false)
  useEffect(() => {
    api('/sessions').then(setList, () => {})
    api('/cleanup').then(r => setTemp(r.bytes), () => {})
  }, [])

  async function clean() {
    setCleaning(true)
    try { setTemp((await api('/cleanup', { method: 'POST' })).bytes) } catch { /* the size just stays */ }
    setCleaning(false)
  }

  if (!list.length) return null
  return (
    <section className="panel">
      <h2>Your sessions</h2>
      <ul className="sessions">
        {list.map((s, i) => <li key={s.id} style={{ '--i': i }}><a href={'#/review/' + s.id}>
          <b>{s.name}</b><span>{s.game}</span><span>{s.created.slice(0, 10)}</span>
          <span className="muted">{s.clip_count} clips · {s.approved_count} approved · {s.exported_count} exported</span>
          {s.missing && <span className="status failed" title="The recording was moved, renamed or deleted">Recording missing</span>}
          <span className={'status ' + s.status}>{STATUS[s.status] || s.status}</span>
        </a></li>)}
      </ul>
      {temp !== null && <div className="row">
        <button className="btn ghost small" onClick={clean} disabled={cleaning || temp < 1e6}>
          {cleaning ? 'Cleaning up…' : temp < 1e6 ? 'Temporary files: nothing to clean up' : `Clean up now (frees ${gb(temp)})`}</button>
        <span className="note">Deletes extracted audio and preview videos. They're made again when needed. Your
          recordings and exported clips are never touched. Files older than 14 days are cleaned up automatically.</span>
      </div>}
    </section>
  )
}

const gb = n => n >= 1e9 ? `${(n / 1e9).toFixed(1)} GB` : `${Math.round(n / 1e6)} MB`
