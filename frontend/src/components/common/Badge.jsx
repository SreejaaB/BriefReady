import { STATUS_META } from '../../utils/constants.js'
import { STATUS_ICONS } from '../../utils/statusIcons.js'

export function Badge({ className = '', icon: Icon, children }) {
  return (
    <span className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${className}`}>
      {Icon && <Icon className="size-3.5" aria-hidden="true" />}
      {children}
    </span>
  )
}

export function StatusBadge({ status }) {
  const meta = STATUS_META[status]
  return <Badge className={meta.badge} icon={STATUS_ICONS[status]}>{meta.label}</Badge>
}
