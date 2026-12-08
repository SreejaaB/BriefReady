import { useEffect, useState } from 'react'
import { CircleAlert, ClipboardList, LayoutDashboard, ListTree, MessagesSquare, RotateCcw, X } from 'lucide-react'
import Button from '../common/Button.jsx'
import { errorTitle, providerName, technicalHint } from '../../services/analysisService.js'
import { loadingMessage } from '../../utils/messages.js'

function useSecondsSince(active = true) {
  const [seconds, setSeconds] = useState(0)
  useEffect(() => {
    if (!active) return undefined
    const started = Date.now()
    const timer = setInterval(() => setSeconds(Math.floor((Date.now() - started) / 1000)), 1000)
    return () => clearInterval(timer)
  }, [active])
  return seconds
}

export function LoadingState({ onCancel }) {
  const seconds = useSecondsSince()
  const msg = loadingMessage(seconds)
  return (
    <section aria-label="Analysis in progress" aria-busy="true" className="animate-fade-in overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-card">
      <div className="h-1 w-full overflow-hidden bg-teal-50" aria-hidden="true">
        <div className="h-full w-1/3 animate-[loading-bar_1.6s_ease-in-out_infinite] rounded-full bg-gradient-to-r from-teal-500 to-emerald-500" />
      </div>
      <div className="flex flex-wrap items-start justify-between gap-4 p-6">
        <div className="flex min-w-0 flex-1 gap-4">
          <span className="relative mt-0.5 flex size-10 shrink-0 items-center justify-center" aria-hidden="true">
            <span className="absolute inset-0 animate-ping rounded-full bg-teal-400/30 motion-reduce:hidden" />
            <span className="relative size-4 rounded-full bg-teal-600" />
          </span>
          <div className="min-w-0">
            <p role="status" className="font-semibold text-navy-950">
              {msg.title} <span className="font-normal text-slate-500 tabular-nums">{seconds}s</span>
            </p>
            <p className="mt-1 text-sm text-slate-600">{msg.detail}</p>
          </div>
        </div>
        {onCancel && (
          <Button variant="secondary" size="sm" icon={X} onClick={onCancel}>
            Cancel
          </Button>
        )}
      </div>
      <div className="grid gap-3 px-6 pb-6 sm:grid-cols-4" aria-hidden="true">
        {[0, 1, 2, 3].map((i) => (
          <div key={i} className="h-16 animate-pulse rounded-xl bg-slate-100" style={{ animationDelay: `${i * 150}ms` }} />
        ))}
      </div>
    </section>
  )
}

const PREVIEW = [
  { icon: LayoutDashboard, title: 'Overview', text: 'Counts, a completeness score and what needs attention.' },
  { icon: ListTree, title: 'Requirements', text: 'Confirmed, unclear, missing and conflicting, with quotes.' },
  { icon: MessagesSquare, title: 'Clarify', text: 'Prioritised questions to send to your client.' },
  { icon: ClipboardList, title: 'Brief', text: 'An editable brief and a deliverables checklist.' },
]

export function EmptyState() {
  return (
    <section aria-labelledby="empty-heading" className="rounded-2xl border border-dashed border-slate-300 p-5">
      <h2 id="empty-heading" className="text-sm font-semibold text-navy-950">What you’ll get</h2>
      <ul className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {PREVIEW.map((p) => (
          <li key={p.title} className="flex gap-3">
            <span className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-white text-teal-700 shadow-card ring-1 ring-slate-200" aria-hidden="true">
              <p.icon className="size-4" />
            </span>
            <span className="text-sm">
              <span className="block font-medium text-navy-950">{p.title}</span>
              <span className="text-slate-600">{p.text}</span>
            </span>
          </li>
        ))}
      </ul>
    </section>
  )
}

export function ErrorState({ error, onRetry }) {
  const wait = error.retryAfterSeconds || 0
  const elapsed = useSecondsSince(wait > 0)
  const remaining = Math.max(0, wait - elapsed)
  const upstreamLine = (name, u) => `${name}: HTTP ${u?.http ?? 'n/a'} ${u?.status ?? ''}`.trim()
  const details = [
    technicalHint(error.code),
    error.code && `Code: ${error.code}`,
    error.status ? `Server HTTP status: ${error.status}` : null,
    ...(error.providers
      ? error.providers.map(
          (p) => `${upstreamLine(`${providerName(p.provider)} (${p.model})`, p.upstream)}, ${p.code}, ${p.attempts ?? 0} attempt(s)`,
        )
      : [error.upstream && upstreamLine(providerName(error.provider), error.upstream), error.attempts && `Attempts: ${error.attempts}`]),
  ].filter(Boolean)

  return (
    <section role="alert" aria-labelledby="error-heading" className="animate-fade-in rounded-2xl border border-red-200 bg-white p-6 shadow-card">
      <div className="flex gap-4">
        <span className="flex size-10 shrink-0 items-center justify-center rounded-full bg-red-50 text-red-700" aria-hidden="true">
          <CircleAlert className="size-5" />
        </span>
        <div className="min-w-0">
          <h2 id="error-heading" className="text-base font-semibold text-navy-950">{errorTitle(error.code)}</h2>
          <p className="mt-1 text-sm text-slate-700">{error.message}</p>
          <p className="mt-1 text-sm text-slate-600">No results are shown because the analysis did not finish. Your request is still in the box above.</p>
          {onRetry && (
            <div className="mt-4">
              <Button variant="primary" icon={RotateCcw} onClick={onRetry} disabled={remaining > 0}>
                {remaining > 0 ? `Try again in ${remaining}s` : 'Try again'}
              </Button>
            </div>
          )}
          {details.length > 0 && (
            <details className="mt-4 text-xs text-slate-500">
              <summary className="cursor-pointer rounded hover:text-navy-800 focus-visible:outline-2 focus-visible:outline-teal-600">Technical details</summary>
              <ul className="mt-1 list-disc pl-5">
                {details.map((d) => <li key={d}>{d}</li>)}
              </ul>
            </details>
          )}
        </div>
      </div>
    </section>
  )
}
