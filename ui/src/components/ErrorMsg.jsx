import { useState } from 'react'

export function CopyReport({ text }) {
  const [copied, setCopied] = useState(false)
  if (!text) return null
  return <button className="btn small ghost" onClick={() => navigator.clipboard.writeText(text).then(() => setCopied(true))}>
    {copied ? 'Copied' : 'Copy error report'}</button>
}

// Every error on screen: the plain-English message plus a "Copy error report" button.
// error is a string or an Error from api() (which carries the engine's report); step names what was being done.
export default function ErrorMsg({ error, step }) {
  if (!error) return null
  const message = error.message ?? String(error)
  const report = error.report || `KonvixKlips\nStep: ${step || 'using the app'}\nError: ${message}`
  return (
    <div className="error-box" role="alert">
      <p className="error">{message}</p>
      <CopyReport text={report} />
    </div>
  )
}
