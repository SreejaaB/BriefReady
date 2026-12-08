import { CircleCheck, CircleDashed, CircleMinus, CircleX, TriangleAlert } from 'lucide-react'
import CopyButton from '../common/CopyButton.jsx'
import { Badge } from '../common/Badge.jsx'
import CompletenessRing from './CompletenessRing.jsx'
import { COMPLETENESS_META } from '../../utils/constants.js'
import { formatCompleteness } from '../../utils/formatResult.js'
import { completenessSummary } from '../../utils/messages.js'

const ICONS = { covered: CircleCheck, partial: CircleDashed, missing: CircleX, conflict: TriangleAlert, not_applicable: CircleMinus }
const READINESS_STYLE = {
  ready: 'bg-teal-50 text-teal-900 ring-teal-600/30',
  partial: 'bg-amber-50 text-amber-950 ring-amber-600/40',
  'not-ready': 'bg-red-50 text-red-900 ring-red-600/30',
}

// Completeness score (calculated from the server's category statuses), with
// the category breakdown and the formula behind "How is this calculated?".
export default function CompletenessPanel({ categories, summary }) {
  const { score, readiness, counts, points, total } = summary
  return (
    <section id="completeness" aria-labelledby="completeness-heading" className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-card">
      <div className="flex items-start justify-between gap-2">
        <h2 id="completeness-heading" className="text-base font-semibold text-navy-950">Requirement completeness</h2>
        <CopyButton getText={() => formatCompleteness(categories, summary)} srLabel="Copy completeness breakdown" />
      </div>
      <div className="mt-3 flex flex-col items-center gap-5 sm:flex-row sm:items-center">
        <CompletenessRing score={score} level={readiness.level} label={readiness.label} />
        <div className="min-w-0 text-center sm:text-left">
          <Badge className={READINESS_STYLE[readiness.level]}>{readiness.label}</Badge>
          <p className="mt-2 text-sm text-slate-700">{completenessSummary(score, counts.conflict)}</p>
          <p className="mt-1 text-xs text-slate-500">A high score does not guarantee the project is ready for development.</p>
        </div>
      </div>

      <details className="group mt-4 rounded-xl bg-slate-50 ring-1 ring-slate-200 ring-inset" data-testid="completeness-details">
        <summary className="cursor-pointer rounded-xl px-4 py-2.5 text-sm font-medium text-navy-800 hover:bg-slate-100 focus-visible:outline-2 focus-visible:outline-teal-600">
          How is this calculated?
        </summary>
        <div className="space-y-3 px-4 pb-4 text-sm text-slate-700">
          <ul className="divide-y divide-slate-200" aria-label="Completeness by category">
            {categories.map((c) => {
              const meta = COMPLETENESS_META[c.status]
              return (
                <li key={c.id} className="flex flex-wrap items-start gap-x-3 gap-y-1 py-2">
                  <span className="w-40 shrink-0 font-medium text-navy-950">{c.label}</span>
                  <Badge className={meta.badge} icon={ICONS[c.status]}>{meta.label}</Badge>
                  <span className="text-xs text-slate-500 tabular-nums">{meta.points === null ? 'not scored' : `${meta.points} pt`}</span>
                  <span className="basis-full text-slate-600 sm:basis-auto sm:flex-1">{c.note}</span>
                </li>
              )
            })}
          </ul>
          <p>
            Each topic gets a status from the checked requirements: <strong>covered</strong> (1 point) when everything in it is
            confirmed, <strong>partly covered</strong> (0.5) when some of it is confirmed or only vaguely stated, and
            <strong> missing</strong> or <strong>conflicting</strong> (0). Topics that don’t apply (for example payment when nothing
            is sold) are marked “Not relevant” and left out.
          </p>
          <p>
            This request scores {points} of {total} relevant {total === 1 ? 'topic' : 'topics'} ({score}%): {counts.covered} covered,{' '}
            {counts.partial} partly covered, {counts.missing} missing, {counts.conflict} conflicting
            {counts.not_applicable ? ` and ${counts.not_applicable} not relevant` : ''}. 85% or more with no conflicts is “Mostly
            complete”, 60% or more is “Partly complete”, anything lower “Needs clarification”.
          </p>
          <p className="font-medium">
            The score is not a guarantee that the project is ready for development. It only shows how many of the usual topics the
            request covers.
          </p>
        </div>
      </details>
    </section>
  )
}
