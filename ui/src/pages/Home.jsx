import { useEffect, useState } from 'react'
import { api, fmt } from '../api.js'
import SettingsPanel from '../components/SettingsPanel.jsx'

const GAMES = ['Fortnite', 'Warzone', 'Apex', 'Rainbow Six Siege', 'Other']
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
      if (!path) return
      setBusy(true)
      const i = await api('/probe', { method: 'POST', body: { path } })
      setInfo(i)
      setLabels(Object.fromEntries(i.tracks.map(t => [t.index, i.tracks.length === 1 ? 'mixed' : guessLabel(t)])))
    } catch (e) { setError(e.message) }
    setBusy(false)
  }

  async function start() {
    setBusy(true); setError('')
    try {
      const { id } = await api('/sessions', { method: 'POST', body: { path: info.path, game, labels, sensitivity: sens } })
      location.hash = '#/review/' + id
    } catch (e) { setError(e.message); setBusy(false) }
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

      {step === 1 && <>
        <button className="btn big" onClick={choose} disabled={busy}>{busy ? 'Reading…' : 'Choose a recording…'}</button>
        <p className="note">Use your own recordings. KonvixKlips only reads the file where it is; it never copies it.</p>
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

      {error && <p className="error" role="alert">{error}</p>}
      <div className="row">
        {step > 1 && <button className="btn ghost" onClick={() => setStep(step - 1)} disabled={busy}>Back</button>}
        {step < 4
          ? <button className="btn" disabled={!canNext} onClick={() => setStep(step + 1)}>Next</button>
          : <button className="btn big" disabled={busy} onClick={start}>Start scan</button>}
      </div>
    </section>
  )
}

const STATUS = { queued: 'Waiting', running: 'Scanning…', done: 'Ready', failed: 'Failed', cancelled: 'Cancelled',
  interrupted: 'Interrupted' }

function Sessions() {
  const [list, setList] = useState([])
  useEffect(() => { api('/sessions').then(setList, () => {}) }, [])
  if (!list.length) return null
  return (
    <section className="panel">
      <h2>Your sessions</h2>
      <ul className="sessions">
        {list.map(s => <li key={s.id}><a href={'#/review/' + s.id}>
          <b>{s.name}</b><span>{s.game}</span><span>{s.created.slice(0, 10)}</span>
          <span className={'status ' + s.status}>{STATUS[s.status] || s.status}</span>
        </a></li>)}
      </ul>
    </section>
  )
}
