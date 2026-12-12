import { ArrowRight, CircleCheck, CircleHelp, Layers, Target, TriangleAlert } from 'lucide-react'
import CopyButton from '../common/CopyButton.jsx'
import { Badge } from '../common/Badge.jsx'
import { describeAffects, formatScope, splitDecisions } from '../../utils/scope.js'

const STATUS_TEXT = { conflict: 'Conflicting', unclear: 'Unclear', missing: 'Not stated' }
const STATUS_TONE = {
  conflict: 'bg-red-50 text-red-800 ring-red-600/30',
  unclear: 'bg-amber-50 text-amber-900 ring-amber-600/40',
  missing: 'bg-rose-50 text-rose-800 ring-rose-600/30',
}

function Decision({ d, onShowQuestion }) {
  return (
    <li className="py-2.5" data-testid="scope-decision">
      <div className="flex flex-wrap items-center gap-2">
        <span className="min-w-0 flex-1 basis-48 text-sm font-medium text-navy-950">{d.title}</span>
        <Badge className={STATUS_TONE[d.status] || STATUS_TONE.missing}>{STATUS_TEXT[d.status] || d.status}</Badge>
      </div>
      <p className="mt-1 text-sm text-slate-600">{d.impact}</p>
      <div className="mt-1.5 flex flex-wrap items-center gap-1.5 text-xs">
        <span className="text-slate-500">Affects:</span>
        {describeAffects(d.affects).map((a) => (
          <span key={a} className="rounded-full bg-slate-100 px-2 py-0.5 font-medium text-navy-800">{a}</span>
        ))}
        {d.questionId && (
          <button
            type="button"
            onClick={() => onShowQuestion(d.questionId)}
            className="ml-auto inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 font-medium text-teal-800 hover:bg-teal-50 focus-visible:outline-2 focus-visible:outline-teal-600"
          >
            See question <ArrowRight className="size-3.5" aria-hidden="true" />
          </button>
        )}
      </div>
    </li>
  )
}

// Confirmed scope versus unresolved scope decisions, built on the server from the checked requirements.
export default function ScopePanel({ scope, onShowQuestion, onNavigate }) {
  const { critical, other } = splitDecisions(scope)
  const type = scope.projectType ?? {}
  return (
    <section aria-labelledby="scope-heading" className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-card" data-testid="scope-panel">
      <div className="flex items-start justify-between gap-2">
        <div>
          <h2 id="scope-heading" className="flex items-center gap-2 text-base font-semibold text-navy-950">
            <Target className="size-4 text-teal-700" aria-hidden="true" />
            Project scope
          </h2>
          <p className="mt-1 flex flex-wrap items-center gap-1.5 text-sm text-slate-700">
            <Layers className="size-4 text-slate-500" aria-hidden="true" />
            Project type: <span className="font-medium text-navy-950" data-testid="project-type">{type.label || 'Not stated'}</span>
          </p>
          {type.note && <p className="mt-1 text-xs text-slate-500">{type.note}</p>}
        </div>
        <CopyButton getText={() => formatScope(scope)} srLabel="Copy project scope" />
      </div>

      <div className="mt-4 grid gap-3 sm:grid-cols-2">
        <button
          type="button"
          onClick={() => onNavigate({ section: 'requirements', filter: 'confirmed' })}
          className="flex items-center gap-3 rounded-xl bg-teal-50/60 px-4 py-3 text-left ring-1 ring-teal-600/20 ring-inset hover:bg-teal-50 focus-visible:outline-2 focus-visible:outline-teal-600"
        >
          <CircleCheck className="size-5 shrink-0 text-teal-700" aria-hidden="true" />
          <span>
            <span className="block text-2xl leading-none font-bold text-navy-950 tabular-nums">{scope.confirmed.length}</span>
            <span className="text-xs text-slate-600">Confirmed in scope (client’s own words)</span>
          </span>
        </button>
        <div className="flex items-center gap-3 rounded-xl bg-amber-50/60 px-4 py-3 ring-1 ring-amber-600/20 ring-inset">
          <TriangleAlert className="size-5 shrink-0 text-amber-700" aria-hidden="true" />
          <span>
            <span className="block text-2xl leading-none font-bold text-navy-950 tabular-nums">{critical.length}</span>
            <span className="text-xs text-slate-600">Unresolved scope-critical decisions</span>
          </span>
        </div>
      </div>

      {critical.length === 0 ? (
        <p className="mt-4 flex items-center gap-2 text-sm text-teal-800">
          <CircleCheck className="size-4" aria-hidden="true" />
          No open decisions that change scope, budget or deadline.
        </p>
      ) : (
        <div className="mt-4">
          <h3 className="text-sm font-semibold text-navy-950">Settle these first</h3>
          <p className="text-xs text-slate-500">They change what is built, what it costs or when it is due. No estimates are given until they are settled.</p>
          <ul className="mt-1 divide-y divide-slate-100">
            {critical.map((d) => <Decision key={d.id} d={d} onShowQuestion={onShowQuestion} />)}
          </ul>
        </div>
      )}

      {other.length > 0 && (
        <details className="mt-3 rounded-xl bg-slate-50 ring-1 ring-slate-200 ring-inset">
          <summary className="flex cursor-pointer items-center gap-2 rounded-xl px-4 py-2.5 text-sm font-medium text-navy-800 hover:bg-slate-100 focus-visible:outline-2 focus-visible:outline-teal-600">
            <CircleHelp className="size-4 text-slate-500" aria-hidden="true" />
            Other open decisions ({other.length})
          </summary>
          <ul className="divide-y divide-slate-200 px-4 pb-2">
            {other.map((d) => <Decision key={d.id} d={d} onShowQuestion={onShowQuestion} />)}
          </ul>
        </details>
      )}
    </section>
  )
}
