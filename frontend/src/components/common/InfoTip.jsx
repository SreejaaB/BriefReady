import { useEffect, useId, useRef, useState } from 'react'
import { Info } from 'lucide-react'

// Click/tap or keyboard toggled explanation. Works on touch screens, closes on
// Escape or when focus or a click moves elsewhere.
export default function InfoTip({ label, children, align = 'left', className = '' }) {
  const [open, setOpen] = useState(false)
  const id = useId()
  const ref = useRef(null)

  useEffect(() => {
    if (!open) return undefined
    const onDown = (e) => ref.current && !ref.current.contains(e.target) && setOpen(false)
    document.addEventListener('pointerdown', onDown)
    return () => document.removeEventListener('pointerdown', onDown)
  }, [open])

  return (
    <span
      ref={ref}
      className={`relative inline-flex align-middle ${className}`}
      onKeyDown={(e) => e.key === 'Escape' && setOpen(false)}
      onBlur={(e) => ref.current && !ref.current.contains(e.relatedTarget) && setOpen(false)}
    >
      <button
        type="button"
        aria-label={label}
        aria-expanded={open}
        aria-controls={id}
        onClick={() => setOpen((o) => !o)}
        className="inline-flex size-7 items-center justify-center rounded-full text-slate-500 transition-colors hover:bg-slate-100 hover:text-navy-800 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-teal-600"
      >
        <Info className="size-4" aria-hidden="true" />
      </button>
      <span
        id={id}
        role="note"
        hidden={!open}
        className={`absolute top-full z-40 mt-1 w-72 max-w-[calc(100vw-2rem)] animate-fade-in rounded-lg border border-slate-200 bg-white p-3 text-left text-sm font-normal text-slate-700 shadow-raised ${align === 'right' ? 'right-0' : 'left-0'}`}
      >
        {children}
      </span>
    </span>
  )
}
