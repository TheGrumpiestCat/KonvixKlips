import { useEffect, useState } from 'react'
import { api } from './api.js'
import ErrorMsg from './components/ErrorMsg.jsx'
import FirstRun from './pages/FirstRun.jsx'
import Home from './pages/Home.jsx'
import Review from './pages/Review.jsx'

// Pages are picked from the address bar: #/setup, #/review/12, or the home page.
export default function App() {
  const [route, setRoute] = useState(location.hash)
  const [settings, setSettings] = useState(null)
  const [error, setError] = useState('')
  const [update, setUpdate] = useState({})

  useEffect(() => {
    const onHash = () => setRoute(location.hash)
    addEventListener('hashchange', onHash)
    return () => removeEventListener('hashchange', onHash)
  }, [])
  useEffect(() => { api('/settings').then(setSettings, setError) }, [])
  useEffect(() => {  // the engine checks GitHub in the background at start-up; ask again once it has had time
    const ask = () => api('/update').then(setUpdate, () => {})
    ask()
    const t = setTimeout(ask, 20000)
    return () => clearTimeout(t)
  }, [])

  let page
  if (error) page = <ErrorMsg error={error} step="Starting the app" />
  else if (!settings) page = <p className="muted">Loading…</p>
  else if (route === '#/setup' || !settings.first_run_done)
    page = <FirstRun settings={settings} setSettings={setSettings}
      onDone={s => { setSettings(old => ({ ...s, wm_version: old.wm_version })); location.hash = '' }} />
  else if (route.startsWith('#/review/'))
    page = <Review key={route} id={Number(route.split('/')[2])} settings={settings} setSettings={setSettings} />
  else page = <Home settings={settings} setSettings={setSettings} />

  return (
    <>
      <header className="top">
        <a href="#" className="logo">Konvix<span>Klips</span></a>
      </header>
      {update.version && !update.hidden && <div className="banner update" role="status">
        <p>KonvixKlips {update.version} is out. Download the new installer and run it; your clips, sessions and
          settings are kept.</p>
        <a className="btn small" href={update.url} target="_blank" rel="noreferrer">Download {update.version}</a>
        <button className="btn small ghost" onClick={() => setUpdate({ ...update, hidden: true })}>Not now</button>
      </div>}
      <main>{page}</main>
    </>
  )
}
