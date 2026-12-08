import { LocateFixed, TriangleAlert } from 'lucide-react'

// One supporting quotation. "Show in request" highlights it in the original
// request panel. Unverified quotes are flagged and cannot be located.
export default function EvidenceQuote({ quote, verified, onShow, label }) {
  return (
    <li className="flex min-w-0 items-start gap-2 rounded-xl bg-slate-50 px-3 py-2 text-sm ring-1 ring-slate-200/70 ring-inset">
      <span className="min-w-0 flex-1">
        {label && <span className="mb-0.5 block text-xs font-semibold text-slate-500">{label}</span>}
        <q className="text-slate-900">{quote}</q>
        {!verified && (
          <span className="mt-1 flex items-center gap-1 text-xs text-red-800">
            <TriangleAlert className="size-3.5" aria-hidden="true" />
            Not found in your request. Don’t rely on this quote.
          </span>
        )}
      </span>
      {verified && (
        <button
          type="button"
          onClick={onShow}
          title="Locate the client’s wording in the original request"
          className="inline-flex shrink-0 items-center gap-1 rounded-lg px-2 py-1 text-xs font-medium text-teal-800 hover:bg-teal-50 focus-visible:outline-2 focus-visible:outline-teal-600"
        >
          <LocateFixed className="size-3.5" aria-hidden="true" />
          Show in request
          <span className="sr-only">(verified quote)</span>
        </button>
      )}
    </li>
  )
}
