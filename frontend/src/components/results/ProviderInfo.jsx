import { ArrowLeftRight } from 'lucide-react'
import { describeProvenance, fallbackReasonText, providerName } from '../../utils/provenance.js'

// Developer-oriented details: which AI service produced the analysis, how long
// it took and whether the automatic backup was used. Shown only on request.
export default function ProviderInfo({ analysis }) {
  if (!analysis?.model) return <p className="text-xs text-slate-500">No service details available.</p>
  return (
    <div className="space-y-1.5">
      <p className="text-xs text-slate-600" data-testid="provenance">{describeProvenance(analysis)}</p>
      {analysis.fallbackUsed && (
        <p className="flex items-start gap-1.5 text-xs text-slate-600" data-testid="fallback-note">
          <ArrowLeftRight className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
          <span>
            Backup service used: Google Gemini {fallbackReasonText(analysis.fallbackReason)}, so {providerName(analysis.provider)} produced
            this analysis. It passed the same evidence checks.
          </span>
        </p>
      )}
    </div>
  )
}
