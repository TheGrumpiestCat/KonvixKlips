import { useState } from 'react'
import { api } from '../api.js'
import ErrorMsg from './ErrorMsg.jsx'
import SubtitleStyle from './SubtitleStyle.jsx'
import WatermarkSettings from './WatermarkSettings.jsx'

// Always-visible side panel.
export default function SettingsPanel({ settings, setSettings }) {
  const [key, setKey] = useState('')
  const [model, setModel] = useState(settings.gemini_model)
  const [tone, setTone] = useState(settings.caption_tone)
  const [msg, setMsg] = useState(null)

  async function save(changes) {
    try {
      const s = await api('/settings', { method: 'POST', body: changes })
      setSettings(old => ({ ...s, wm_version: old.wm_version }))
    } catch (e) { setMsg({ ok: false, message: e }) }
  }

  async function testKey() {
    setMsg({ ok: true, message: 'Testing…' })
    if (key.trim()) { await save({ gemini_key: key.trim() }); setKey('') }
    setMsg(await api('/settings/test-key', { method: 'POST', body: {} }).catch(e => ({ ok: false, message: e })))
  }

  const [importMsg, setImportMsg] = useState(null)
  async function importFile(e) {
    const file = e.target.files[0]
    e.target.value = ''  // picking the same file again still triggers
    if (!file) return
    try {
      const s = await api('/settings/import', { method: 'POST', body: JSON.parse(await file.text()) })
      setSettings({ ...s, wm_version: Date.now() })  // new watermark image: reload it
      setTone(s.caption_tone)
      setImportMsg({ ok: true, message: 'Settings loaded.' })
    } catch (err) {
      setImportMsg({ ok: false, message: err instanceof SyntaxError
        ? "That file isn't a KonvixKlips settings file. Pick the file made by \"Export settings\"." : err })
    }
  }

  async function browse() {
    const { path } = await api('/pick', { method: 'POST', body: { kind: 'folder' } })
    if (path) save({ export_folder: path })
  }

  return (
    <aside className="panel side">
      <h2>Settings</h2>
      <label className="field">Gemini key {settings.has_key ? <span className="ok">saved ✓</span> : <span className="error">not set</span>}
        <input type="password" value={key} onChange={e => setKey(e.target.value)}
          placeholder={settings.has_key ? 'Paste a new key to replace it' : 'Paste your key here'} autoComplete="off" />
      </label>
      <button className="btn small" onClick={testKey}>{key.trim() ? 'Save and test' : 'Test key'}</button>
      {msg && (msg.ok ? <p className="ok" role="status">{msg.message}</p> : <ErrorMsg error={msg.message} step="Testing the Gemini key" />)}

      <label className="field">Gemini model
        <input value={model} onChange={e => setModel(e.target.value)} onBlur={() => model.trim() && save({ gemini_model: model.trim() })} />
      </label>

      <label className="field">Speech model
        <select value={settings.whisper_model} onChange={e => save({ whisper_model: e.target.value })}>
          <option value="small">Small (better, default)</option>
          <option value="base">Base (faster, for slower PCs)</option>
        </select>
      </label>

      <label className="field">Caption tone
        <input value={tone} onChange={e => setTone(e.target.value)} onBlur={() => save({ caption_tone: tone.trim() || 'hype and funny' })} />
      </label>

      <div className="field">Export folder
        <p className="path">{settings.export_folder}</p>
        <button className="btn small ghost" onClick={browse}>Change…</button>
      </div>

      <h3>Subtitles</h3>
      <SubtitleStyle settings={settings} setSettings={setSettings} />

      <h3>Watermark</h3>
      <WatermarkSettings settings={settings} setSettings={setSettings} />

      <h3>Share your settings</h3>
      <p className="note">Saves your subtitle style, caption tone, censor and watermark to a file you can load into
        another KonvixKlips. Your Gemini key is never included.</p>
      <div className="row tight">
        <a className="btn small ghost" href="/api/settings/export" download>Export settings</a>
        <label className="btn small ghost">Import settings…
          <input type="file" accept=".json,application/json" hidden onChange={importFile} />
        </label>
      </div>
      {importMsg && (importMsg.ok ? <p className="ok" role="status">{importMsg.message}</p> : <ErrorMsg error={importMsg.message} step="Importing settings" />)}

      <a className="link" href="#/setup">Run the setup wizard again</a>
    </aside>
  )
}
