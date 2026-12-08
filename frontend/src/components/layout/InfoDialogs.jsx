import { Info, ListOrdered } from 'lucide-react'
import InfoDialog from '../common/InfoDialog.jsx'
import { STEPS } from '../../data/steps.js'

export function HowItWorksDialog({ open, onClose, onStart }) {
  return (
    <InfoDialog open={open} onClose={onClose} title="How BriefReady works" icon={ListOrdered}>
      <ol className="space-y-4">
        {STEPS.map((s, i) => (
          <li key={s.title} className="flex gap-3">
            <span className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-navy-950 text-sm font-semibold text-white" aria-hidden="true">{i + 1}</span>
            <div>
              <p className="font-semibold text-navy-950"><span className="sr-only">Step {i + 1}: </span>{s.title}</p>
              <p>{s.text}</p>
            </div>
          </li>
        ))}
      </ol>
      <div className="mt-5 space-y-2 rounded-xl bg-slate-50 p-4 ring-1 ring-slate-200 ring-inset">
        <p className="font-semibold text-navy-950">What you get</p>
        <ul className="list-disc space-y-1 pl-5">
          <li><strong>Overview:</strong> counts, a completeness score and what needs attention first.</li>
          <li><strong>Requirements:</strong> confirmed, unclear, missing and conflicting items, each linked to the client’s wording.</li>
          <li><strong>Clarify:</strong> prioritised questions you can edit and send to the client.</li>
          <li><strong>Brief:</strong> an editable project brief and a deliverables checklist you can copy or print.</li>
        </ul>
        <p className="text-slate-600">
          BriefReady checks that every quote really appears in the request. That proves the wording exists, not that the AI
          understood it correctly, so always review the results.
        </p>
      </div>
      {onStart && (
        <button
          type="button"
          onClick={onStart}
          className="mt-5 inline-flex w-full items-center justify-center rounded-xl bg-teal-700 px-4 py-2.5 font-semibold text-white hover:bg-teal-800 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-600"
        >
          Start with a request
        </button>
      )}
    </InfoDialog>
  )
}

export function AboutDialog({ open, onClose }) {
  return (
    <InfoDialog open={open} onClose={onClose} title="About BriefReady" icon={Info}>
      <p>
        <strong className="text-navy-950">BriefReady</strong> helps freelancers, developers and project managers turn an informal
        client request into a clear, reviewable project brief before any work is estimated or built.
      </p>
      <ul className="mt-4 list-disc space-y-1.5 pl-5">
        <li>No accounts, no database: your request is not stored.</li>
        <li>Requests are analysed by Google Gemini, with Groq as an automatic backup. Both are third-party AI services.</li>
        <li>Results are AI-generated and can be incomplete or wrong. Review them before sharing.</li>
      </ul>
      <div className="mt-5 rounded-xl border border-slate-200 p-4">
        <p className="text-xs font-semibold tracking-wide text-slate-500 uppercase">Hackathon entry</p>
        <p className="mt-1 text-navy-950">Built by <strong>Team Marvel</strong> (Sreeja B and Kaavya S) for <strong>CodeCrafters India 2026</strong>.</p>
      </div>
    </InfoDialog>
  )
}
