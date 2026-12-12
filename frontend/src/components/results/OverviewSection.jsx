import { ArrowRight, CircleCheck, CircleHelp, CircleX, MessageCircleQuestion, ShieldCheck, TriangleAlert } from 'lucide-react'
import CompletenessPanel from './CompletenessPanel.jsx'
import ScopePanel from './ScopePanel.jsx'
import { describeServerChecks } from '../../utils/serverChecks.js'

const CARDS = [
  { key: 'confirmed', label: 'Confirmed', hint: 'Clearly stated', icon: CircleCheck, tone: 'text-teal-700 bg-teal-50', bar: 'bg-teal-500' },
  { key: 'unclear', label: 'Unclear', hint: 'Too vague to build', icon: CircleHelp, tone: 'text-amber-700 bg-amber-50', bar: 'bg-amber-500' },
  { key: 'missing', label: 'Missing', hint: 'Not provided yet', icon: CircleX, tone: 'text-rose-700 bg-rose-50', bar: 'bg-rose-400' },
  { key: 'conflict', label: 'Conflicts', hint: 'Contradictory', icon: TriangleAlert, tone: 'text-red-700 bg-red-50', bar: 'bg-red-600' },
]
const ATTENTION_ICONS = { conflict: TriangleAlert, question: MessageCircleQuestion, unclear: CircleHelp, missing: CircleX }
const ATTENTION_TONES = { conflict: 'text-red-700', question: 'text-navy-700', unclear: 'text-amber-700', missing: 'text-rose-700' }

export default function OverviewSection({ summaryText, counts, completeness, categories, attention, validation, onNavigate, scope, onShowQuestion }) {
  const corrections = describeServerChecks(validation)
  return (
    <div className="space-y-5">
      {summaryText && <p className="text-[15px] text-slate-700">{summaryText}</p>}

      <ul className="grid grid-cols-2 gap-3 lg:grid-cols-4" aria-label="Requirement counts">
        {CARDS.map((c) => (
          <li key={c.key}>
            <button
              type="button"
              onClick={() => onNavigate({ section: 'requirements', filter: c.key })}
              className="group relative flex h-full w-full flex-col overflow-hidden rounded-2xl border border-slate-200/80 bg-white p-4 text-left shadow-card transition-all hover:-translate-y-0.5 hover:shadow-raised focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-600"
              aria-label={`${counts[c.key]} ${c.label.toLowerCase()}. Show in Requirements`}
            >
              <span className={`absolute inset-x-0 top-0 h-1 ${c.bar}`} aria-hidden="true" />
              <span className="flex items-center justify-between">
                <span className={`flex size-9 items-center justify-center rounded-xl ${c.tone}`} aria-hidden="true">
                  <c.icon className="size-[18px]" />
                </span>
                <ArrowRight className="size-4 text-slate-300 transition-colors group-hover:text-navy-700" aria-hidden="true" />
              </span>
              <span className="mt-3 text-3xl leading-none font-bold text-navy-950 tabular-nums">{counts[c.key]}</span>
              <span className="mt-1 text-sm font-medium text-navy-900">{c.label}</span>
              <span className="text-xs text-slate-500">{c.hint}</span>
            </button>
          </li>
        ))}
      </ul>

      <div className="grid items-start gap-5 xl:grid-cols-2">
        <CompletenessPanel categories={categories} summary={completeness} />

        <section aria-labelledby="attention-heading" className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-card">
          <h2 id="attention-heading" className="text-base font-semibold text-navy-950">Needs your attention</h2>
          {attention.length === 0 ? (
            <p className="mt-3 flex items-center gap-2 text-sm text-teal-800">
              <CircleCheck className="size-4" aria-hidden="true" />
              Nothing urgent found. Review the brief before you share it.
            </p>
          ) : (
            <ul className="mt-3 divide-y divide-slate-100">
              {attention.map((a) => {
                const Icon = ATTENTION_ICONS[a.tone] || CircleHelp
                return (
                  <li key={a.key}>
                    <button
                      type="button"
                      onClick={() => onNavigate(a.target)}
                      className="group flex w-full items-center gap-3 rounded-lg px-1 py-2.5 text-left text-sm hover:bg-slate-50 focus-visible:outline-2 focus-visible:outline-teal-600"
                    >
                      <Icon className={`size-4 shrink-0 ${ATTENTION_TONES[a.tone]}`} aria-hidden="true" />
                      <span className="flex-1 text-navy-950">{a.text}</span>
                      <ArrowRight className="size-4 text-slate-400 group-hover:text-navy-700" aria-hidden="true" />
                    </button>
                  </li>
                )
              })}
            </ul>
          )}

          {corrections.length > 0 && (
            <details className="mt-4 rounded-xl bg-slate-50 px-4 py-2.5 text-sm text-slate-700 ring-1 ring-slate-200 ring-inset" data-testid="server-checks">
              <summary className="flex cursor-pointer items-center gap-2 font-medium text-navy-800">
                <ShieldCheck className="size-4 text-teal-700" aria-hidden="true" />
                BriefReady corrected {corrections.length === 1 ? '1 thing' : `${corrections.length} things`} in the AI output
              </summary>
              <ul className="mt-2 list-disc pl-5">
                {corrections.map((line) => <li key={line}>{line}</li>)}
              </ul>
            </details>
          )}
        </section>
      </div>

      {scope && <ScopePanel scope={scope} onShowQuestion={onShowQuestion} onNavigate={onNavigate} />}
    </div>
  )
}
