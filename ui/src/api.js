// Talks to the engine. Errors come back as plain-English messages.
export async function api(path, { method = 'GET', body } = {}) {
  let r
  try {
    r = await fetch('/api' + path, {
      method,
      headers: body ? { 'Content-Type': 'application/json' } : {},
      body: body && JSON.stringify(body),
    })
  } catch (e) {
    throw Object.assign(new Error("Can't reach KonvixKlips. Is the black KonvixKlips window still open? If not, start it again."),
      { report: `KonvixKlips\nStep: ${method} ${path}\nError: engine not reachable (${e.message})` })
  }
  const data = await r.json().catch(() => ({}))
  if (!r.ok) {
    const d = data.detail
    throw Object.assign(new Error(typeof d === 'string' ? d : `The engine said no (error ${r.status}).`),
      { report: data.report || `KonvixKlips\nStep: ${method} ${path}\nError: HTTP ${r.status}` })
  }
  return data
}

// 4523.2 -> "1:15:23"
export function fmt(sec) {
  const s = Math.max(0, Math.round(sec))
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), r = s % 60
  const mm = h ? String(m).padStart(2, '0') : m
  return (h ? h + ':' : '') + mm + ':' + String(r).padStart(2, '0')
}
