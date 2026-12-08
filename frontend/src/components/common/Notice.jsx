const TONES = {
  info: 'border-navy-200 bg-navy-50 text-navy-900',
  warning: 'border-amber-300 bg-amber-50 text-amber-950',
  neutral: 'border-slate-200 bg-white text-slate-700',
}

export default function Notice({ tone = 'info', icon: Icon, title, children, className = '' }) {
  return (
    <div className={`flex gap-3 rounded-lg border px-4 py-3 text-sm ${TONES[tone]} ${className}`}>
      {Icon && <Icon className="mt-0.5 size-4 shrink-0" aria-hidden="true" />}
      <div>
        {title && <p className="font-semibold">{title}</p>}
        <div className={title ? 'mt-0.5' : ''}>{children}</div>
      </div>
    </div>
  )
}
