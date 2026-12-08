import { useEffect, useRef } from 'react'
import { X } from 'lucide-react'

// Native <dialog>: focus is trapped while open, Escape closes it, and focus
// returns to the button that opened it.
export default function InfoDialog({ open, onClose, title, icon: Icon, children, wide = false }) {
  const ref = useRef(null)
  const opener = useRef(null)

  useEffect(() => {
    const dialog = ref.current
    if (!dialog) return
    if (open && !dialog.open) {
      opener.current = document.activeElement
      dialog.showModal()
    }
    if (!open && dialog.open) {
      dialog.close()
      opener.current?.focus?.()
    }
  }, [open])

  const headingId = `${title.replace(/\W+/g, '-').toLowerCase()}-dialog-title`
  return (
    <dialog
      ref={ref}
      aria-labelledby={headingId}
      onCancel={(e) => {
        e.preventDefault()
        onClose()
      }}
      onClick={(e) => e.target === ref.current && onClose()}
      className={`m-auto max-h-[calc(100dvh-2rem)] ${wide ? 'w-[min(40rem,calc(100%-2rem))]' : 'w-[min(32rem,calc(100%-2rem))]'} overflow-y-auto rounded-2xl border border-slate-200 bg-white p-0 text-slate-700 shadow-raised backdrop:bg-navy-950/50 backdrop:backdrop-blur-[2px]`}
    >
      <div className="flex items-start gap-3 border-b border-slate-100 px-6 py-4">
        {Icon && (
          <span className="mt-0.5 flex size-9 shrink-0 items-center justify-center rounded-xl bg-teal-50 text-teal-700" aria-hidden="true">
            <Icon className="size-5" />
          </span>
        )}
        <h2 id={headingId} className="flex-1 pt-1.5 text-lg font-semibold text-navy-950">{title}</h2>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close"
          className="inline-flex size-9 items-center justify-center rounded-lg text-slate-500 hover:bg-slate-100 hover:text-navy-900 focus-visible:outline-2 focus-visible:outline-teal-600"
        >
          <X className="size-5" aria-hidden="true" />
        </button>
      </div>
      <div className="px-6 py-5 text-sm leading-relaxed">{children}</div>
    </dialog>
  )
}
