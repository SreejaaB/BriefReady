import { useEffect, useId, useRef } from 'react'
import { TriangleAlert } from 'lucide-react'
import Button from './Button.jsx'

// Native <dialog> gives focus trapping, Escape to close and a modal backdrop.
export default function ConfirmDialog({ open, title, message, confirmLabel, cancelLabel = 'Cancel', onConfirm, onCancel }) {
  const ref = useRef(null)
  const uid = useId()

  useEffect(() => {
    const dialog = ref.current
    if (!dialog) return
    if (open && !dialog.open) dialog.showModal()
    if (!open && dialog.open) dialog.close()
  }, [open])

  return (
    <dialog
      ref={ref}
      onCancel={(e) => {
        e.preventDefault()
        onCancel()
      }}
      aria-labelledby={`${uid}-title`}
      aria-describedby={`${uid}-message`}
      className="m-auto w-[min(28rem,calc(100%-2rem))] rounded-xl border border-slate-200 bg-white p-0 shadow-xl backdrop:bg-navy-950/40"
    >
      <div className="flex gap-3 p-5">
        <span className="flex size-9 shrink-0 items-center justify-center rounded-full bg-amber-50 text-amber-700" aria-hidden="true">
          <TriangleAlert className="size-5" />
        </span>
        <div>
          <h2 id={`${uid}-title`} className="text-base font-semibold text-navy-950">{title}</h2>
          <p id={`${uid}-message`} className="mt-1 text-sm text-slate-600">{message}</p>
        </div>
      </div>
      <div className="flex flex-col-reverse gap-2 border-t border-slate-100 px-5 py-4 sm:flex-row sm:justify-end">
        <Button variant="secondary" onClick={onCancel} autoFocus>{cancelLabel}</Button>
        <Button variant="danger" onClick={onConfirm}>{confirmLabel}</Button>
      </div>
    </dialog>
  )
}
