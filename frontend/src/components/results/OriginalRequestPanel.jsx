import { ChevronDown, CircleCheck, Quote, TriangleAlert } from 'lucide-react'
import CopyButton from '../common/CopyButton.jsx'
import InfoTip from '../common/InfoTip.jsx'
import { STATUS_META } from '../../utils/constants.js'
import { segmentText } from '../../utils/evidence.js'
import { plural } from '../../utils/messages.js'

const LEGEND = ['confirmed', 'unclear', 'conflict']
const STYLE_NAMES = { confirmed: 'solid', unclear: 'dashed', conflict: 'wavy', clarified: 'dotted' }

// The client's request exactly as submitted, with evidence highlights. On large
// screens it is a sticky side panel; on small screens it collapses (open prop)
// so it never forces a two-column layout.
export default function OriginalRequestPanel({ text, spans, notFound, totalQuotes, activeId, itemTitles, onSelect, injectionDetected, collapsible, open, onToggle }) {
  const segments = segmentText(text, spans)

  return (
    <section id="original-request" aria-labelledby="original-request-heading" className="rounded-2xl border border-slate-200/80 bg-white shadow-card">
      <div className="flex items-center justify-between gap-2 px-4 py-3 lg:px-5 lg:pt-4">
        <h2 id="original-request-heading" className="min-w-0 flex-1 text-base font-semibold text-navy-950">
          {collapsible ? (
            <button
              type="button"
              onClick={onToggle}
              aria-expanded={open}
              aria-controls="original-request-body"
              className="flex w-full items-center gap-2 rounded-lg text-left focus-visible:outline-2 focus-visible:outline-teal-600"
            >
              <span className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-navy-50 text-navy-700" aria-hidden="true">
                <Quote className="size-4" />
              </span>
              Original request
              <span className="ml-auto text-xs font-normal text-slate-500">{open ? 'Hide' : 'Show'}</span>
              <ChevronDown className={`size-5 text-slate-500 transition-transform ${open ? 'rotate-180' : ''}`} aria-hidden="true" />
            </button>
          ) : (
            <span className="flex items-center gap-2">
              <span className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-navy-50 text-navy-700" aria-hidden="true">
                <Quote className="size-4" />
              </span>
              Original request
            </span>
          )}
        </h2>
        <CopyButton getText={() => text} srLabel="Copy original request" />
      </div>

      <div id="original-request-body" hidden={collapsible && !open}
        className="px-4 pb-4 lg:px-5 lg:pb-5">
        <p className="mb-2 text-xs text-slate-500">Exactly as you submitted it; client answers are kept separately and never added here. Select a highlighted phrase to see the requirement it supports.</p>
        <div
          data-testid="request-text"
          className="max-h-[22rem] overflow-y-auto rounded-xl bg-slate-50 p-4 text-[15px] leading-7 break-words whitespace-pre-wrap text-slate-900 ring-1 ring-slate-200 ring-inset lg:max-h-[calc(100vh-21rem)]"
        >
          {segments.map((seg) => {
            if (seg.spans.length === 0) return <span key={seg.start}>{seg.text}</span>
            const primary = seg.spans[0]
            const isActive = seg.spans.some((s) => s.itemId === activeId)
            const labels = [...new Set(seg.spans.map((s) => `${STATUS_META[s.status].label}: ${itemTitles[s.itemId]}`))]
            return (
              <mark
                key={seg.start}
                data-item={seg.spans.map((s) => s.itemId).join(' ')}
                role="button"
                tabIndex={0}
                aria-pressed={isActive}
                aria-label={`“${seg.text}”. Evidence for ${labels.join('; ')}`}
                title={labels.join('\n')}
                onClick={() => onSelect(primary.itemId, 'request')}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault()
                    onSelect(primary.itemId, 'request')
                  }
                }}
                className={`cursor-pointer rounded-sm text-inherit underline decoration-2 underline-offset-4 transition-shadow hover:brightness-95 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-navy-700 ${STATUS_META[primary.status].mark} ${isActive ? 'shadow-[0_0_0_2px_var(--color-navy-800)]' : ''}`}
              >
                {seg.text}
              </mark>
            )
          })}
        </div>

        <ul className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-600" aria-label="Highlight legend">
          {[...LEGEND, ...(spans.some((x) => x.status === 'clarified') ? ['clarified'] : [])].map((s) => (
            <li key={s} className="flex items-center gap-1.5">
              <span className={`rounded-sm px-1 underline decoration-2 underline-offset-4 ${STATUS_META[s].mark}`} aria-hidden="true">Aa</span>
              {STATUS_META[s].label} <span className="text-slate-500">({STYLE_NAMES[s]})</span>
            </li>
          ))}
        </ul>

        {injectionDetected && (
          <p className="mt-3 flex gap-1.5 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-950 ring-1 ring-amber-600/30 ring-inset" data-testid="injection-note">
            <TriangleAlert className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
            <span>Part of this request looks like instructions to the AI (for example “ignore previous instructions”). It was treated as text, not followed.</span>
          </p>
        )}

        <div className="mt-3 border-t border-slate-100 pt-3 text-sm" data-testid="evidence-check">
          {notFound.length === 0 ? (
            <p className="flex items-center gap-1.5 text-teal-800">
              <CircleCheck className="size-4 shrink-0" aria-hidden="true" />
              <span>{plural(totalQuotes, 'supporting quote')} verified against your request.</span>
              <InfoTip label="What does verified mean?">
                Every quote shown as evidence was found word for word in your original request. This proves the wording exists. It
                does not prove the AI interpreted it correctly, so review each requirement.
              </InfoTip>
            </p>
          ) : (
            <div className="text-red-800">
              <p className="flex items-center gap-1.5 font-medium">
                <TriangleAlert className="size-4 shrink-0" aria-hidden="true" />
                {notFound.length} of {totalQuotes} quotes were not found in your request.
              </p>
              <ul className="mt-1 list-disc pl-6">
                {notFound.map((n) => (
                  <li key={`${n.itemId}-${n.quote}`}>“{n.quote}” ({itemTitles[n.itemId]})</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      </div>
    </section>
  )
}
