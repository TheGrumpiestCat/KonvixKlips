import { api } from '../api.js'

// Subtitle look. Changes show instantly in every preview and are used by the next export.
export default function SubtitleStyle({ settings, setSettings, compact }) {
  const save = changes => {
    setSettings({ ...settings, ...changes }) // show it right away
    api('/settings', { method: 'POST', body: changes }).then(s => setSettings(old => ({ ...s, wm_version: old.wm_version })))
  }
  return (
    <div className={compact ? 'substyle compact' : 'substyle'}>
      <label className="field inline">Highlight
        <input type="color" value={settings.sub_color} onChange={e => save({ sub_color: e.target.value })} />
      </label>
      <label className="field inline">Size
        <select value={settings.sub_size} onChange={e => save({ sub_size: e.target.value })}>
          <option value="S">Small</option><option value="M">Medium</option><option value="L">Large</option>
        </select>
      </label>
      <label className="field inline">Gameplay
        <select value={settings.frame} onChange={e => save({ frame: e.target.value })} disabled={settings.split}>
          <option value="fit">Fit (whole screen)</option>
          <option value="bigger">Bigger (sides cut)</option>
          <option value="full">Full screen (more cut)</option>
        </select>
      </label>
      <label className="check">
        <input type="checkbox" checked={settings.split} onChange={e => save({ split: e.target.checked })} />
        Split screen
      </label>
      <label className="check">
        <input type="checkbox" checked={settings.show_title} onChange={e => save({ show_title: e.target.checked })} />
        Title on video
      </label>
      <label className="check">
        <input type="checkbox" checked={settings.censor} onChange={e => save({ censor: e.target.checked })} />
        Censor swear words
      </label>
    </div>
  )
}
