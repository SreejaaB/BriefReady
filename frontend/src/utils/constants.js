// Must match MAX_REQUEST_CHARS in backend/.env.example.
export const MAX_REQUEST_CHARS = 5000
export const MIN_REQUEST_CHARS = 20

export const STATUS_ORDER = ['confirmed', 'unclear', 'missing']

// Text labels and icons go with every colour so status never depends on colour alone.
export const STATUS_META = {
  confirmed: {
    label: 'Confirmed',
    plural: 'Confirmed requirements',
    description: 'Clearly stated by your client, with their own words as evidence.',
    empty: 'Nothing was stated clearly enough to confirm.',
    badge: 'bg-teal-50 text-teal-800 ring-teal-600/30',
    mark: 'bg-teal-100 decoration-teal-700 decoration-solid',
    accent: 'text-teal-700',
  },
  unclear: {
    label: 'Unclear',
    plural: 'Unclear requirements',
    description: 'Mentioned, but too vague to build from. Ask your client.',
    empty: 'Nothing unclear. Everything mentioned was specific.',
    badge: 'bg-amber-50 text-amber-900 ring-amber-600/40',
    mark: 'bg-amber-100 decoration-amber-700 decoration-dashed',
    accent: 'text-amber-700',
  },
  missing: {
    label: 'Missing',
    plural: 'Missing requirements',
    description: 'Important details your client hasn’t provided yet.',
    empty: 'No important details are missing.',
    badge: 'bg-rose-50 text-rose-800 ring-rose-600/30',
    mark: '',
    accent: 'text-rose-700',
  },
  // Request wording that a client answer has since clarified or replaced (kept as history).
  clarified: {
    label: 'Clarified by client answer',
    plural: 'Clarified statements',
    description: 'Wording from the request that a later client answer clarified or replaced.',
    empty: '',
    badge: 'bg-violet-50 text-violet-800 ring-violet-600/30',
    mark: 'bg-violet-100 decoration-violet-700 decoration-dotted',
    accent: 'text-violet-700',
  },
  conflict: {
    label: 'Conflict',
    plural: 'Conflicts',
    description: 'Your client has given conflicting instructions. Clarify these before starting.',
    empty: 'No conflicting instructions found.',
    badge: 'bg-red-50 text-red-800 ring-red-600/30',
    mark: 'bg-red-100 decoration-red-700 decoration-wavy',
    accent: 'text-red-700',
  },
}

export const PRIORITY_ORDER = ['high', 'medium', 'low']

export const PRIORITY_META = {
  high: { label: 'High priority', short: 'High', badge: 'bg-navy-900 text-white ring-navy-900' },
  medium: { label: 'Medium priority', short: 'Medium', badge: 'bg-navy-100 text-navy-900 ring-navy-300' },
  low: { label: 'Low priority', short: 'Low', badge: 'bg-white text-slate-700 ring-slate-300' },
}

// Points per completeness status. Shown to the user so the score is transparent.
export const COMPLETENESS_META = {
  covered: { label: 'Covered', points: 1, badge: 'bg-teal-50 text-teal-800 ring-teal-600/30' },
  partial: { label: 'Partly covered', points: 0.5, badge: 'bg-amber-50 text-amber-900 ring-amber-600/40' },
  missing: { label: 'Missing', points: 0, badge: 'bg-rose-50 text-rose-800 ring-rose-600/30' },
  conflict: { label: 'Conflicting', points: 0, badge: 'bg-red-50 text-red-800 ring-red-600/30' },
  // Not relevant to this request (e.g. payment when nothing is sold): shown, but not scored.
  not_applicable: { label: 'Not relevant', points: null, badge: 'bg-slate-50 text-slate-700 ring-slate-300' },
}

