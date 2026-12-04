import { useState } from 'react'
import ErrorMsg from '../components/ErrorMsg.jsx'
import { api } from '../api.js'
import WatermarkSettings from '../components/WatermarkSettings.jsx'

// Shown once on a fresh install (and again from the settings panel). Every step can be skipped.
export default function FirstRun({ settings, setSettings, onDone }) {
  const [step, setStep] = useState(0)
  const [key, setKey] = useState('')
  const [test, setTest] = useState(null)
  const [busy, setBusy] = useState(false)
  const [folder, setFolder] = useState(settings.export_folder)

  async function finish() {
    onDone(await api('/settings', { method: 'POST', body: { first_run_done: true, export_folder: folder } }))
  }

  async function saveAndTest() {
    setBusy(true); setTest(null)
    try {
      await api('/settings', { method: 'POST', body: { gemini_key: key.trim() } })
      setTest(await api('/settings/test-key', { method: 'POST', body: {} }))
    } catch (e) { setTest({ ok: false, message: e }) }
    setBusy(false)
  }

  async function browse() {
    const { path } = await api('/pick', { method: 'POST', body: { kind: 'folder' } })
    if (path) setFolder(path)
  }

  const steps = [
    <>
      <h1>Welcome to <span className="neon">KonvixKlips</span></h1>
      <p>KonvixKlips listens to your long gaming recordings, finds the best moments, and lines them up as short
        vertical clips for TikTok, Shorts and Reels.</p>
      <p>Setup takes about two minutes. First you'll get a free Gemini key, which lets Google's AI judge which
        moments are funny or hype.</p>
    </>,
    <>
      <h1>Get a free Gemini key</h1>
      <ol className="steps">
        <li>Open <a href="https://aistudio.google.com/apikey" target="_blank" rel="noreferrer">Google AI Studio</a> and
          sign in with your Google account.</li>
        <li>Click <b>Create API key</b>. If it asks, pick or create a project; the default is fine.</li>
        <li>Click the copy button next to the new key (a long string of letters and numbers).</li>
        <li>Come back here and click <b>Next</b>.</li>
      </ol>
      <p className="note">Only the text of what's said near each moment goes to Google; your video and audio never
        leave this PC. On the free tier, Google may use that text to improve its models.</p>
    </>,
    <>
      <h1>Paste and test your key</h1>
      <label className="field">Gemini key
        <input type="password" value={key} onChange={e => setKey(e.target.value)} placeholder="Paste your key here" autoComplete="off" />
      </label>
      <button className="btn" disabled={!key.trim() || busy} onClick={saveAndTest}>{busy ? 'Testing…' : 'Save and test'}</button>
      {test && (test.ok ? <p className="ok" role="status">{test.message}</p> : <ErrorMsg error={test.message} step="Testing the Gemini key" />)}
      <p className="note">The key is saved only on this PC, in your app data folder.</p>
    </>,
    <>
      <h1>Where should finished clips go?</h1>
      <p className="path">{folder}</p>
      <button className="btn ghost" onClick={browse}>Choose a different folder…</button>
    </>,
    <>
      <h1>Add a watermark? <span className="muted">(optional)</span></h1>
      <p>Upload your logo or name as a PNG image and it can go in a corner of every exported clip.
        You can change or remove it any time in Settings.</p>
      <WatermarkSettings settings={settings} setSettings={setSettings} />
    </>,
  ]
  const last = step === steps.length - 1

  return (
    <section className="panel wizard">
      <p className="muted">Step {step + 1} of {steps.length}</p>
      {steps[step]}
      <div className="row">
        {step > 0 && <button className="btn ghost" onClick={() => setStep(step - 1)}>Back</button>}
        <button className="btn" onClick={() => (last ? finish() : setStep(step + 1))}>{last ? 'Finish' : 'Next'}</button>
        <button className="link" onClick={finish}>Skip setup</button>
      </div>
    </section>
  )
}
