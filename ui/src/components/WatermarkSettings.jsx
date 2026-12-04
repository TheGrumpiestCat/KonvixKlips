import { useState } from 'react'
import ErrorMsg from './ErrorMsg.jsx'
import { api } from '../api.js'

const CORNERS = [['tl', 'Top left'], ['tr', 'Top right'], ['bl', 'Bottom left'], ['br', 'Bottom right']]

// Upload one PNG (see-through parts stay see-through) and choose where it goes on exported clips.
export default function WatermarkSettings({ settings, setSettings }) {
  const [error, setError] = useState('')
  const keep = s => setSettings(old => ({ ...s, wm_version: old.wm_version }))
  const save = changes => {
    setSettings({ ...settings, ...changes })
    api('/settings', { method: 'POST', body: changes }).then(keep, e => setError(e))
  }

  async function upload(e) {
    const file = e.target.files[0]
    e.target.value = ''
    if (!file) return
    setError('')
    const r = await fetch('/api/watermark', { method: 'POST', headers: { 'Content-Type': 'image/png' }, body: file })
    const d = await r.json().catch(() => ({}))
    if (!r.ok) return setError(Object.assign(new Error(d.detail || 'Upload failed.'), { report: d.report }))
    setSettings({ ...d, wm_version: Date.now() })
  }

  async function remove() {
    keep(await api('/watermark', { method: 'DELETE' }))
  }

  return (
    <div className="watermark">
      {settings.has_watermark && <img className="wm-thumb" src={`/api/watermark?v=${settings.wm_version || 0}`} alt="Your watermark" />}
      <label className="btn small ghost upload">
        {settings.has_watermark ? 'Replace image…' : 'Upload a PNG…'}
        <input type="file" accept="image/png" onChange={upload} />
      </label>
      <ErrorMsg error={error} step="Uploading a watermark" />
      {settings.has_watermark && <>
        <label className="check">
          <input type="checkbox" checked={settings.watermark_on} onChange={e => save({ watermark_on: e.target.checked })} />
          Add it to exports by default
        </label>
        <label className="field">Corner
          <select value={settings.watermark_corner} onChange={e => save({ watermark_corner: e.target.value })}>
            {CORNERS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
        </label>
        <label className="field">Size: {settings.watermark_size}% of the width
          <input type="range" min="5" max="60" value={settings.watermark_size}
            onChange={e => save({ watermark_size: Number(e.target.value) })} />
        </label>
        <label className="field">Opacity: {settings.watermark_opacity}%
          <input type="range" min="5" max="100" step="5" value={settings.watermark_opacity}
            onChange={e => save({ watermark_opacity: Number(e.target.value) })} />
        </label>
        <button className="link" onClick={remove}>Remove watermark</button>
      </>}
    </div>
  )
}
