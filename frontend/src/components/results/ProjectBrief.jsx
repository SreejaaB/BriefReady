import { CircleHelp, PencilLine, Printer, Undo2 } from 'lucide-react'
import CopyButton from '../common/CopyButton.jsx'
import SourceBadge from '../common/SourceBadge.jsx'
import Button from '../common/Button.jsx'
import Tooltip from '../common/Tooltip.jsx'
import { Badge } from '../common/Badge.jsx'
import { formatBrief } from '../../utils/formatResult.js'
import PrintableBrief from './PrintableBrief.jsx'
import { printBrief } from '../../utils/print.js'

// The brief as a document: headings are read-only, the text under each heading
// is editable. Edits never change the original request or re-run the analysis.
export default function ProjectBrief({ fields, title, analysis, onChange, onRevert, onTakeUpdate, onKeepEdit }) {
  const editedCount = fields.filter((f) => f.value !== f.original).length
  return (
    <section id="brief" aria-labelledby="brief-heading" className="scroll-mt-28">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <p className="flex items-center gap-1.5 text-sm text-slate-600">
          <PencilLine className="size-4 text-teal-700" aria-hidden="true" />
          Click any section to edit it. {editedCount > 0 && <span className="font-medium text-navy-800">{editedCount} edited.</span>}
        </p>
        <div className="flex flex-wrap gap-2">
          <Tooltip text="Open the print dialog to print the brief or save it as a PDF" align="end">
            {(tipId) => (
              <Button variant="secondary" size="sm" icon={Printer} onClick={printBrief} aria-describedby={tipId}>
                Print or save as PDF
              </Button>
            )}
          </Tooltip>
          <CopyButton getText={() => formatBrief(fields, title)} label="Copy brief" title="Copy the brief, including your latest edits" />
        </div>
      </div>

      <PrintableBrief fields={fields} title={title} analysis={analysis} />

      <article className="rounded-2xl border border-slate-200/80 bg-white shadow-card">
        <header className="border-b border-slate-100 px-5 pt-6 pb-5 sm:px-8">
          <p className="text-xs font-semibold tracking-widest text-teal-700 uppercase">Project brief</p>
          <h2 id="brief-heading" className="mt-1 text-2xl font-bold tracking-tight text-navy-950">{title}</h2>
          <p className="mt-2 text-sm text-slate-600">
            Based on your client’s confirmed requirements. Anything marked <strong className="font-semibold text-amber-800">To be confirmed</strong> still
            needs an answer. Applying client answers in Clarify updates this brief; your own edits are kept. Editing here does not change the original request or other sections.
          </p>
        </header>
        <div className="divide-y divide-slate-100">
          {fields.map((f) => {
            const edited = f.value !== f.original
            const tbc = /to be confirmed/i.test(f.value)
            const inputId = `brief-${f.id}`
            const isExcluded = f.id === 'excluded'
            return (
              <div key={f.id} className={`px-5 py-4 sm:px-8 ${isExcluded ? 'bg-slate-50/70' : ''}`}>
                <div className="mb-1.5 flex flex-wrap items-center gap-2">
                  <label htmlFor={inputId} className="text-sm font-semibold text-navy-950">{isExcluded ? 'Out of scope' : f.label}</label>
                  {isExcluded && <span className="text-xs text-slate-500">The client said these are not needed</span>}
                  {tbc && <Badge className="bg-amber-50 text-amber-900 ring-amber-600/40" icon={CircleHelp}>Needs confirmation</Badge>}
                  <SourceBadge edited={edited} />
                  {edited && (
                    <Button variant="ghost" size="sm" icon={Undo2} onClick={() => onRevert(f.id)} className="ml-auto" aria-label={`Revert ${f.label} to the generated text`}>
                      Revert
                    </Button>
                  )}
                </div>
                {f.staleEdit && (
                  <div className="mb-2 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-950 ring-1 ring-amber-600/30 ring-inset" role="status">
                    <p>
                      {f.removed
                        ? 'A client answer changed the analysis and this section is no longer generated. Your edited text is kept.'
                        : 'A client answer updated this section, but you had edited it, so your text was kept.'}
                    </p>
                    {!f.removed && <p className="mt-1 text-xs whitespace-pre-wrap text-amber-900">Updated text: {f.original}</p>}
                    <div className="mt-2 flex flex-wrap gap-2">
                      <Button variant="secondary" size="sm" onClick={() => onTakeUpdate(f.id)}>{f.removed ? 'Remove this section' : 'Use updated text'}</Button>
                      <Button variant="ghost" size="sm" onClick={() => onKeepEdit(f.id)}>Keep my edit</Button>
                    </div>
                  </div>
                )}
                <textarea
                  id={inputId}
                  value={f.value}
                  onChange={(e) => onChange(f.id, e.target.value)}
                  rows={Math.max(1, f.value.split('\n').length)}
                  className={`block w-full resize-y rounded-lg border px-3 py-2 text-[15px] leading-relaxed text-slate-800 transition-colors [field-sizing:content] hover:border-slate-300 hover:bg-white focus:border-teal-600 focus:bg-white focus:ring-4 focus:ring-teal-600/15 focus:outline-none ${
                    edited ? 'border-navy-200 bg-navy-50/50' : tbc ? 'border-transparent bg-amber-50/40' : 'border-transparent bg-slate-50/60'
                  }`}
                />
              </div>
            )
          })}
        </div>
      </article>
    </section>
  )
}
