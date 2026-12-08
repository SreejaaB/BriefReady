import Tooltip from './Tooltip.jsx'

// Small secondary action: an icon with a tooltip on desktop and a visible text
// label on small (touch) screens, so it never depends on hover.
export default function IconAction({ icon: Icon, label, tooltip, onClick, tone = 'default', disabled, ...props }) {
  const tones = {
    default: 'text-slate-600 hover:bg-navy-50 hover:text-navy-900',
    danger: 'text-slate-600 hover:bg-red-50 hover:text-red-700',
  }
  return (
    <Tooltip text={tooltip} align="end">
      {(tipId) => (
        <button
          type="button"
          onClick={onClick}
          disabled={disabled}
          aria-label={label}
          aria-describedby={tipId}
          className={`inline-flex min-h-9 min-w-9 items-center justify-center gap-1.5 rounded-lg px-2 text-sm font-medium transition-colors focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-teal-600 disabled:opacity-40 ${tones[tone]}`}
          {...props}
        >
          <Icon className="size-4 shrink-0" aria-hidden="true" />
          <span className="sm:hidden" aria-hidden="true">{label.split(' ')[0]}</span>
        </button>
      )}
    </Tooltip>
  )
}
