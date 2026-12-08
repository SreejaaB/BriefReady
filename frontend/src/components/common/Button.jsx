const VARIANTS = {
  primary: 'bg-teal-700 text-white shadow-sm shadow-teal-900/20 hover:bg-teal-800 active:translate-y-px disabled:bg-slate-300 disabled:text-slate-600 disabled:shadow-none',
  secondary: 'bg-white text-navy-900 shadow-sm ring-1 ring-inset ring-slate-300 hover:bg-slate-50 hover:ring-slate-400 active:translate-y-px disabled:text-slate-400',
  ghost: 'text-navy-800 hover:bg-navy-50 disabled:text-slate-400',
  danger: 'bg-red-700 text-white hover:bg-red-800',
}
const SIZES = {
  sm: 'gap-1.5 px-2.5 py-1.5 text-sm',
  md: 'gap-2 px-4 py-2.5 text-sm',
  lg: 'gap-2 px-5 py-3 text-base',
}

export default function Button({ variant = 'secondary', size = 'md', icon: Icon, children, className = '', type = 'button', ...props }) {
  return (
    <button
      type={type}
      className={`inline-flex items-center justify-center min-h-9 rounded-lg font-medium transition-all focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-600 disabled:cursor-not-allowed ${VARIANTS[variant]} ${SIZES[size]} ${className}`}
      {...props}
    >
      {Icon && <Icon className="size-4 shrink-0" aria-hidden="true" />}
      {children}
    </button>
  )
}
