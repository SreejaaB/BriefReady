import { FlaskConical, Lock, Sparkles } from 'lucide-react'
import Notice from './Notice.jsx'

// Shown next to the request box, before anything is sent. Compact first line,
// full details on demand. Must keep naming both third-party AI services.
export function PrivacyNotice({ className = '' }) {
  return (
    <div className={`flex gap-2.5 rounded-xl bg-slate-50 px-3.5 py-3 text-sm text-slate-700 ring-1 ring-slate-200 ring-inset ${className}`} data-testid="privacy-notice">
      <Lock className="mt-0.5 size-4 shrink-0 text-navy-700" aria-hidden="true" />
      <div className="min-w-0">
        <p>
          <span className="font-medium text-navy-950">Your request is sent to Google Gemini for analysis</span> (or to Groq if Gemini
          is unavailable). Remove names, contact details and anything confidential first.
        </p>
        <details className="group mt-1">
          <summary className="cursor-pointer text-sm font-medium text-teal-800 hover:underline">Privacy details</summary>
          <p className="mt-1.5">
            Your request is sent to Google’s Gemini API for analysis. If Gemini is unavailable, it is sent to Groq’s API instead.
            Both are third-party AI services with their own data policies. BriefReady has no accounts or database: it does not
            store your request or write it to its logs. Your edits stay in this browser tab and are gone when you close it.
          </p>
        </details>
      </div>
    </div>
  )
}

// One notice for all generated content (replaces a badge on every item).
export function HumanReviewNotice({ className = '' }) {
  return (
    <div className={`flex items-start gap-2.5 rounded-xl bg-navy-50 px-3.5 py-2.5 text-sm text-navy-900 ring-1 ring-navy-100 ring-inset ${className}`} data-testid="ai-notice">
      <Sparkles className="mt-0.5 size-4 shrink-0 text-teal-700" aria-hidden="true" />
      <p>
        <span className="font-semibold">AI-generated results.</span> They can be wrong or incomplete. Check them against the
        original request and confirm open points with your client before relying on them.
      </p>
    </div>
  )
}

export function MockDataNotice({ className }) {
  return (
    <Notice tone="warning" icon={FlaskConical} title="Demonstration data, not AI output" className={className}>
      These results were written by hand to preview the interface. Nothing here was generated from your input.
    </Notice>
  )
}
