import { useId } from 'react'

// Hover AND keyboard-focus tooltip for secondary controls. The control keeps its
// own accessible name (aria-label); the tooltip text is linked with
// aria-describedby so screen readers hear the explanation too. On touch screens
// the controls that use it also show a visible text label (see IconAction).
export default function Tooltip({ text, children, side = 'top', align = 'center', className = '' }) {
  const id = useId()
  const pos = `${side === 'bottom' ? 'top-full mt-1.5' : 'bottom-full mb-1.5'} ${align === 'end' ? 'right-0' : 'left-1/2 -translate-x-1/2'}`
  return (
    <span className={`group/tip relative inline-flex ${className}`}>
      {children(id)}
      <span
        id={id}
        role="tooltip"
        className={`pointer-events-none absolute z-40 hidden w-max max-w-56 animate-fade-in rounded-md bg-navy-950 px-2 py-1 text-xs font-normal text-white shadow-lg group-focus-within/tip:block group-hover/tip:block ${pos}`}
      >
        {text}
      </span>
    </span>
  )
}
