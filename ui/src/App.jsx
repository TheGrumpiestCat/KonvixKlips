import { useEffect, useState } from 'react'
import { api } from './api.js'
import ErrorMsg from './components/ErrorMsg.jsx'
import FirstRun from './pages/FirstRun.jsx'
import Home from './pages/Home.jsx'
import Library from './pages/Library.jsx'
import PatchNotes from './pages/PatchNotes.jsx'
import Review from './pages/Review.jsx'

// Pages are picked from the address bar: #/setup, #/review/12, #/library, #/notes, or the home page.
export default function App() {
  const [route, setRoute] = useState(location.hash)
  const [settings, setSettings] = useState(null)
  const [error, setError] = useState('')
  const [update, setUpdate] = useState({})
  const [updateError, setUpdateError] = useState('')
  const [closed, setClosed] = useState(false)
  // Start-up splash: once per browser tab, at least 1.3 s, and until the settings are in. 'out' = fading away.
  const [splash, setSplash] = useState(sessionStorage.getItem('booted') ? null : 'on')
  const [minDone, setMinDone] = useState(false)
  useEffect(() => { const t = setTimeout(() => setMinDone(true), 1300); return () => clearTimeout(t) }, [])
  useEffect(() => {
    if (splash !== 'on' || !minDone || !(settings || error)) return
    sessionStorage.setItem('booted', '1')
    setSplash('out')
  }, [splash, minDone, settings, error])
  useEffect(() => {  // remove it once the fade is done
    if (splash !== 'out') return
    const t = setTimeout(() => setSplash(null), 450)
    return () => clearTimeout(t)
  }, [splash])

  useEffect(() => {
    const onHash = () => setRoute(location.hash)
    addEventListener('hashchange', onHash)
    return () => removeEventListener('hashchange', onHash)
  }, [])
  useEffect(() => { api('/settings').then(setSettings, setError) }, [])
  // Browsers only let a page close its own tab while the tab has a single history entry, so moving between pages
  // replaces the entry instead of adding one (the Back button has nothing to go back to).
  useEffect(() => {
    const onClick = e => {
      const a = e.target.closest?.('a[href^="#"]')
      if (!a || e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return
      e.preventDefault()
      location.replace(a.getAttribute('href'))
    }
    document.addEventListener('click', onClick)
    return () => document.removeEventListener('click', onClick)
  }, [])
  useEffect(() => {  // when KonvixKlips quits (tray → Quit, or an update), close this tab
    let misses = 0
    const t = setInterval(() => fetch('/api/ping', { cache: 'no-store' }).then(r => r.ok, () => false).then(ok => {
      misses = ok ? 0 : misses + 1
      if (misses === 2) { clearInterval(t); setClosed(true); window.close() }  // if the browser refuses, the note shows
    }), 2000)
    return () => clearInterval(t)
  }, [])
  useEffect(() => {  // the engine checks GitHub and downloads the update in the background; keep asking
    const ask = () => api('/update').then(r => setUpdate(old => ({ ...r, hidden: old.hidden, updating: old.updating })),
      () => {})
    ask()
    const t = setInterval(ask, 5000)
    return () => clearInterval(t)
  }, [])

  let page
  if (error) page = <ErrorMsg error={error} step="Starting the app" />
  else if (!settings) page = <p className="muted">Loading…</p>
  else if (route === '#/setup' || !settings.first_run_done)
    page = <FirstRun settings={settings} setSettings={setSettings}
      onDone={s => { setSettings(old => ({ ...s, wm_version: old.wm_version })); location.replace('#') }} />
  else if (route.startsWith('#/review/'))
    page = <Review key={route} id={Number(route.split('/')[2])} settings={settings} setSettings={setSettings} />
  else if (route === '#/library') page = <Library />
  else if (route === '#/notes') page = <PatchNotes settings={settings} />
  else page = <Home settings={settings} setSettings={setSettings} />

  return (
    <>
      {splash && <div className={'splash ' + splash} role="status" aria-label="KonvixKlips is starting">
        <img src="/favicon.png" alt="" />
        <div className="logo">Konvix<span>Klips</span></div>
        <div className="splash-bar"><div /></div>
        <p className="muted">Getting your clips ready…</p>
      </div>}
      <header className="top">
        <a href="#" className="logo">Konvix<span>Klips</span></a>
        <nav className="nav">
          {[['#', 'Sessions'], ['#/library', 'Library'], ['#/notes', 'Patch notes']].map(([href, label]) => {
            const on = href === '#' ? !['#/library', '#/notes'].includes(route) : route === href
            return <a key={href} href={href} className={on ? 'on' : ''} aria-current={on ? 'page' : undefined}>{label}</a>
          })}
        </nav>
        {settings?.version && <span className="version muted">v{settings.version}</span>}
      </header>
      {update.version && !update.hidden && <div className="banner update" role="status">
        {update.updating ? <p>Updating to {update.version}… KonvixKlips opens again in a new tab when it's done
          (about a minute). You can close this tab.</p>
          : update.downloading ? <p>Downloading KonvixKlips {update.version} in the background… An Update now
            button shows up here when it's ready.</p>
          : update.ready ? <>
            <p>KonvixKlips {update.version} is ready. Click Update now: KonvixKlips closes, updates in about a minute
              and opens again. Or it updates by itself the next time you start it. Your clips, sessions and settings
              are kept.</p>
            <button className="btn small" onClick={() => api('/update/install', { method: 'POST' })
              .then(() => setUpdate({ ...update, updating: true }), setUpdateError)}>Update now</button>
          </> : <>
            <p>KonvixKlips {update.version} is out. Download the new installer and run it; your clips, sessions and
              settings are kept.</p>
            <a className="btn small" href={update.url} target="_blank" rel="noreferrer">Download {update.version}</a>
          </>}
        {!update.updating && !update.downloading && <button className="btn small ghost" onClick={() => setUpdate({ ...update, hidden: true })}>
          Not now</button>}
        <ErrorMsg error={updateError} step="Updating" />
      </div>}
      {closed && <div className="closed-note" role="status">
        <p><b>KonvixKlips was closed.</b> You can close this tab. Open KonvixKlips from the Start menu to use it again.</p>
      </div>}
      <main><div className="page" key={route.split('/').slice(0, 2).join('/') || '#'}>{page}</div></main>
    </>
  )
}
