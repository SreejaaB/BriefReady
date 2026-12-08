const COLORS = { ready: '#0d9488', partial: '#d97706', 'not-ready': '#dc2626' }

// Circular score. The number is the server-built completeness score; the ring
// is decoration, so the meter role and text carry the meaning.
export default function CompletenessRing({ score, level, label, size = 132 }) {
  const r = 52
  const c = 2 * Math.PI * r
  return (
    <div
      role="meter"
      aria-label="Requirement completeness"
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={score}
      aria-valuetext={`${score}%, ${label}`}
      className="relative shrink-0"
      style={{ width: size, height: size }}
    >
      <svg viewBox="0 0 120 120" className="size-full -rotate-90" aria-hidden="true">
        <circle cx="60" cy="60" r={r} fill="none" stroke="#e2e8f0" strokeWidth="10" />
        <circle
          cx="60"
          cy="60"
          r={r}
          fill="none"
          stroke={COLORS[level]}
          strokeWidth="10"
          strokeLinecap="round"
          strokeDasharray={c}
          strokeDashoffset={c * (1 - score / 100)}
          className="transition-[stroke-dashoffset] duration-700 ease-out"
        />
      </svg>
      <span className="absolute inset-0 flex flex-col items-center justify-center" aria-hidden="true">
        <span className="text-3xl font-bold text-navy-950 tabular-nums">{score}%</span>
        <span className="text-[11px] font-medium tracking-wide text-slate-500 uppercase">complete</span>
      </span>
    </div>
  )
}
