// BriefReady mark: a folded document whose lines resolve into a check mark
// (a vague request becoming a verified brief).
export default function Logo({ className = 'size-8' }) {
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden="true" focusable="false">
      <defs>
        <linearGradient id="br-logo-bg" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#14b8a6" />
          <stop offset="1" stopColor="#0f766e" />
        </linearGradient>
      </defs>
      <rect width="32" height="32" rx="8" fill="url(#br-logo-bg)" />
      <path d="M10 7.5h8.5l4.5 4.5v12.5a1.5 1.5 0 0 1-1.5 1.5h-11A1.5 1.5 0 0 1 9 24.5v-15A2 2 0 0 1 10 7.5z" fill="#fff" />
      <path d="M18.5 7.5V11a1 1 0 0 0 1 1H23" fill="#ccfbf1" />
      <path d="M12 13.5h5M12 16.5h3" stroke="#94a3b8" strokeWidth="1.5" strokeLinecap="round" />
      <path d="m12.5 20.5 2.2 2.2 4.8-5" fill="none" stroke="#0d9488" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}
