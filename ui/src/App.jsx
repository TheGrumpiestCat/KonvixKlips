import { useEffect, useState } from 'react'
import { api } from './api.js'
import FirstRun from './pages/FirstRun.jsx'
import Home from './pages/Home.jsx'
import Review from './pages/Review.jsx'

// Pages are picked from the address bar: #/setup, #/review/12, or the home page.
export default function App() {
  const [route, setRoute] = useState(location.hash)
  const [settings, setSettings] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    const onHash = () => setRoute(location.hash)
    addEventListener('hashchange', onHash)
    return () => removeEventListener('hashchange', onHash)
  }, [])
  useEffect(() => { api('/settings').then(setSettings, e => setError(e.message)) }, [])

  let page
  if (error) page = <p className="error">Can't reach the engine: {error}. Is the KonvixKlips window still open?</p>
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
      <main>{page}</main>
    </>
  )
}
