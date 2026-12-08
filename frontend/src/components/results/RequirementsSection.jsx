import { useRef } from 'react'
import { Eye, Info, MessageCircleQuestion } from 'lucide-react'
import CopyButton from '../common/CopyButton.jsx'
import EvidenceQuote from './EvidenceQuote.jsx'
import { STATUS_META } from '../../utils/constants.js'
import { STATUS_ICONS } from '../../utils/statusIcons.js'
import { FILTERS } from '../../utils/workspace.js'
import { formatConflicts, formatRequirements } from '../../utils/formatResult.js'

const TAB_STYLE = {
  confirmed: 'aria-selected:bg-teal-50 aria-selected:text-teal-900 aria-selected:ring-teal-600/40',
  unclear: 'aria-selected:bg-amber-50 aria-selected:text-amber-950 aria-selected:ring-amber-600/40',
  missing: 'aria-selected:bg-rose-50 aria-selected:text-rose-900 aria-selected:ring-rose-600/40',
  conflict: 'aria-selected:bg-red-50 aria-selected:text-red-900 aria-selected:ring-red-600/40',
}
const CARD_ACCENT = {
  confirmed: 'border-l-teal-500',
  unclear: 'border-l-amber-500',
  missing: 'border-l-rose-400',
  conflict: 'border-l-red-600',
}
const LABELS = { confirmed: 'Confirmed', unclear: 'Unclear', missing: 'Missing', conflict: 'Conflicts' }

function cardClass(status, active) {
  return `scroll-mt-32 rounded-2xl border border-l-4 bg-white p-4 shadow-card transition-shadow focus:outline-none sm:p-5 ${CARD_ACCENT[status]} ${
    active ? 'border-navy-700 ring-2 ring-navy-700/25' : 'border-slate-200/80'
  }`
}

function RequirementCard({ r, verifiedKeys, active, onSelect }) {
  const Icon = STATUS_ICONS[r.status]
  return (
    <li id={`item-${r.id}`} tabIndex={-1} className={cardClass(r.status, active)}>
      <div className="flex items-start gap-2.5">
        <Icon className={`mt-0.5 size-5 shrink-0 ${STATUS_META[r.status].accent}`} aria-label={STATUS_META[r.status].label} role="img" />
        <div className="min-w-0 flex-1">
          <h3 className="flex flex-wrap items-center gap-2 font-semibold text-navy-950">
            {r.title}
            {r.preference && (
              <span className="rounded-full bg-navy-50 px-2 py-0.5 text-xs font-medium text-navy-800 ring-1 ring-navy-200 ring-inset" title="The client stated this as a preference, not a must">
                Preference
              </span>
            )}
          </h3>
          {r.detail && r.detail !== r.title && <p className="mt-0.5 text-sm text-slate-700">{r.detail}</p>}
        </div>
      </div>
      {r.reason && (
        <p className="mt-3 flex gap-1.5 text-sm text-slate-700">
          <Info className="mt-0.5 size-4 shrink-0 text-slate-400" aria-hidden="true" />
          <span>
            <span className="font-medium text-navy-950">{r.status === 'unclear' ? 'What needs clarifying:' : r.status === 'missing' ? 'Why it matters:' : 'Note:'}</span> {r.reason}
          </span>
        </p>
      )}
      {r.review && (
        <p className="mt-3 flex gap-1.5 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-950 ring-1 ring-amber-600/30 ring-inset">
          <Eye className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
          <span><span className="font-medium">Check this:</span> {r.review}</span>
        </p>
      )}
      {r.evidence.length > 0 ? (
        <ul className="mt-3 space-y-2" aria-label={`Client wording for ${r.title}`}>
          {r.evidence.map((q) => (
            <EvidenceQuote key={q} quote={q} verified={verifiedKeys.has(`${r.id}::${q}`)} onShow={() => onSelect(r.id, 'card')} />
          ))}
        </ul>
      ) : (
        <p className="mt-3 text-xs text-slate-500">Not mentioned by the client.</p>
      )}
    </li>
  )
}

function ConflictCard({ c, verifiedKeys, active, onSelect }) {
  return (
    <li id={`item-${c.id}`} tabIndex={-1} className={cardClass('conflict', active)}>
      <div className="flex items-start gap-2.5">
        <STATUS_ICONS.conflict className="mt-0.5 size-5 shrink-0 text-red-700" aria-label="Conflict" role="img" />
        <div className="min-w-0 flex-1">
          <h3 className="font-semibold text-navy-950">{c.title}</h3>
          <p className="mt-0.5 text-sm text-slate-700">{c.explanation}</p>
        </div>
      </div>
      <ul className="mt-3 grid gap-2 md:grid-cols-[1fr_auto_1fr] md:items-stretch" aria-label={`Conflicting statements about ${c.title}`}>
        {c.evidence.map((q, i) => (
          <ConflictSide key={q} index={i} q={q} c={c} verifiedKeys={verifiedKeys} onSelect={onSelect} last={i === c.evidence.length - 1} />
        ))}
      </ul>
      <p className="mt-3 flex gap-2 rounded-lg bg-navy-50 px-3 py-2 text-sm text-navy-950 ring-1 ring-navy-100 ring-inset">
        <MessageCircleQuestion className="mt-0.5 size-4 shrink-0 text-navy-700" aria-hidden="true" />
        <span><span className="font-semibold">Ask your client:</span> {c.question}</span>
      </p>
    </li>
  )
}

function ConflictSide({ index, q, c, verifiedKeys, onSelect, last }) {
  return (
    <>
      <EvidenceQuote label={`Statement ${String.fromCharCode(65 + index)}`} quote={q} verified={verifiedKeys.has(`${c.id}::${q}`)} onShow={() => onSelect(c.id, 'card')} />
      {!last && (
        <li aria-hidden="true" className="flex items-center justify-center text-xs font-bold tracking-wide text-red-700 uppercase">
          vs
        </li>
      )}
    </>
  )
}

export default function RequirementsSection({ requirements, conflicts, counts, filter, onFilter, verifiedKeys, activeId, onSelect }) {
  const tabRefs = useRef({})
  const items = filter === 'conflict' ? conflicts : requirements.filter((r) => r.status === filter)

  function onKeyDown(e) {
    const i = FILTERS.indexOf(filter)
    const next = e.key === 'ArrowRight' ? FILTERS[(i + 1) % FILTERS.length] : e.key === 'ArrowLeft' ? FILTERS[(i + FILTERS.length - 1) % FILTERS.length] : null
    if (!next) return
    e.preventDefault()
    onFilter(next)
    tabRefs.current[next]?.focus()
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div role="tablist" aria-label="Requirement categories" className="flex flex-wrap gap-2" onKeyDown={onKeyDown}>
          {FILTERS.map((f) => {
            const Icon = STATUS_ICONS[f]
            return (
              <button
                key={f}
                ref={(el) => (tabRefs.current[f] = el)}
                type="button"
                role="tab"
                id={`filter-${f}`}
                aria-selected={filter === f}
                aria-controls="requirements-list"
                tabIndex={filter === f ? 0 : -1}
                onClick={() => onFilter(f)}
                className={`inline-flex min-h-10 items-center gap-1.5 rounded-xl bg-white px-3 py-2 text-sm font-medium text-slate-700 shadow-card ring-1 ring-slate-200 ring-inset transition-colors hover:bg-slate-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-600 ${TAB_STYLE[f]}`}
              >
                <Icon className={`size-4 ${STATUS_META[f].accent}`} aria-hidden="true" />
                {LABELS[f]}
                <span className="rounded-full bg-slate-900/5 px-1.5 text-xs tabular-nums">{counts[f]}</span>
              </button>
            )
          })}
        </div>
        <CopyButton
          getText={() => (filter === 'conflict' ? formatConflicts(conflicts) : formatRequirements(requirements, filter))}
          label="Copy list"
          srLabel={`Copy ${LABELS[filter].toLowerCase()} list`}
        />
      </div>

      <div id="requirements-list" role="tabpanel" aria-labelledby={`filter-${filter}`}>
        <p className="mb-3 text-sm text-slate-600">{STATUS_META[filter].description}</p>
        {items.length === 0 ? (
          <p className="rounded-2xl border border-dashed border-slate-300 px-4 py-8 text-center text-sm text-slate-600">{STATUS_META[filter].empty}</p>
        ) : (
          <ul className="space-y-3">
            {filter === 'conflict'
              ? items.map((c) => <ConflictCard key={c.id} c={c} verifiedKeys={verifiedKeys} active={activeId === c.id} onSelect={onSelect} />)
              : items.map((r) => <RequirementCard key={r.id} r={r} verifiedKeys={verifiedKeys} active={activeId === r.id} onSelect={onSelect} />)}
          </ul>
        )}
      </div>
    </div>
  )
}
