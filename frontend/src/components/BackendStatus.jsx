import { useEffect, useState } from 'react'
import { getHealth } from '../services/api.js'

// User-facing: "Service available" or "Service unavailable". The developer
// details (which AI keys are configured, fallback on/off) sit behind a small
// disclosure. Never shows keys or other secrets: /api/health does not return them.
export default function BackendStatus() {
  const [state, setState] = useState({ status: 'loading', data: null })

  useEffect(() => {
    let cancelled = false
    getHealth()
      .then((data) => !cancelled && setState({ status: 'ok', data }))
      .catch(() => !cancelled && setState({ status: 'error', data: null }))
    return () => {
      cancelled = true
    }
  }, [])

  const text = { loading: 'Checking service…', ok: 'Service available', error: 'Service unavailable' }[state.status]
  const dot = { loading: 'bg-slate-400', ok: 'bg-emerald-500', error: 'bg-red-600' }[state.status]
  const d = state.data
  const dev =
    state.status === 'ok'
      ? [`Backend connected`, `Gemini key ${d?.gemini_configured ? 'set' : 'not set'}`, `Groq fallback ${d?.failover_enabled ? 'on' : 'off'}`]
      : state.status === 'error'
        ? ['The BriefReady backend did not answer /api/health. Check that it is running.']
        : []

  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
      <p className="flex items-center gap-2" role="status">
        <span className={`size-2 rounded-full ${dot}`} aria-hidden="true" />
        {text}
      </p>
      {dev.length > 0 && (
        <details className="text-xs text-slate-500">
          <summary className="cursor-pointer rounded hover:text-navy-800 focus-visible:outline-2 focus-visible:outline-teal-600">Developer details</summary>
          <p className="mt-1" data-testid="dev-status">{dev.join(' · ')}</p>
        </details>
      )}
    </div>
  )
}
