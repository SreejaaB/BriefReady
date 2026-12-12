import { useState } from 'react'
import { Check, ListChecks, Pencil, Plus, Trash2, X } from 'lucide-react'
import SectionCard from '../common/SectionCard.jsx'
import CopyButton from '../common/CopyButton.jsx'
import SourceBadge from '../common/SourceBadge.jsx'
import Button from '../common/Button.jsx'
import IconAction from '../common/IconAction.jsx'
import { formatChecklist } from '../../utils/formatResult.js'

function ChecklistItem({ item, onToggle, onEdit, onRemove, onAcknowledge }) {
  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState(item.text)
  const checkboxId = `check-${item.id}`

  function save() {
    const text = draft.trim()
    if (text) onEdit(item.id, text)
    else setDraft(item.text)
    setEditing(false)
  }

  function cancel() {
    setDraft(item.text)
    setEditing(false)
  }

  return (
    <li className={`flex items-start gap-3 rounded-xl border p-3 transition-colors ${item.done ? 'border-teal-200 bg-teal-50/40' : 'border-slate-200/80 bg-white'}`}>
      <span className="relative mt-0.5 flex size-6 shrink-0 items-center justify-center">
        <input
          id={checkboxId}
          type="checkbox"
          checked={item.done}
          onChange={() => onToggle(item.id)}
          className="peer size-6 cursor-pointer appearance-none rounded-full border-2 border-slate-300 bg-white transition-colors checked:border-teal-600 checked:bg-teal-600 hover:border-teal-500 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-600"
        />
        <Check className="pointer-events-none absolute size-4 text-white opacity-0 peer-checked:animate-pop peer-checked:opacity-100" aria-hidden="true" />
      </span>
      <div className="min-w-0 flex-1">
        {editing ? (
          <form
            onSubmit={(e) => {
              e.preventDefault()
              save()
            }}
            className="flex flex-col gap-2 sm:flex-row"
          >
            <label htmlFor={`edit-${item.id}`} className="sr-only">Edit task</label>
            <input
              id={`edit-${item.id}`}
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={(e) => e.key === 'Escape' && cancel()}
              autoFocus
              className="min-h-10 min-w-0 flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-sm focus:border-teal-600 focus:ring-2 focus:ring-teal-600/20 focus:outline-none"
            />
            <div className="flex gap-2">
              <Button type="submit" variant="primary" size="sm" icon={Check}>Save</Button>
              <Button variant="secondary" size="sm" icon={X} onClick={cancel}>Cancel</Button>
            </div>
          </form>
        ) : (
          <>
            <label htmlFor={checkboxId} className={`block cursor-pointer pt-0.5 text-sm transition-colors ${item.done ? 'text-slate-500 line-through' : 'text-slate-900'}`}>
              {item.text}
            </label>
            {item.outOfScope && (
              <p className="mt-1.5 text-xs text-amber-900" role="status">
                No longer backed by a confirmed requirement after a client answer. Kept because you ticked or edited it; delete it if it no longer applies.
              </p>
            )}
            {item.changed && !item.outOfScope && (
              <p className="mt-1.5 flex flex-wrap items-center gap-2 text-xs text-amber-900" role="status">
                The requirement behind this task changed after a client answer{item.text !== item.originalText ? ` (now: “${item.originalText}”)` : ''}. Check it still applies.
                <button type="button" onClick={() => onAcknowledge(item.id)} className="font-medium underline underline-offset-2 focus-visible:outline-2 focus-visible:outline-teal-600">OK</button>
              </p>
            )}
            {(item.origin === 'user' || item.text !== item.originalText) && (
              <div className="mt-1.5">
                <SourceBadge edited={item.origin === 'generated' && item.text !== item.originalText} added={item.origin === 'user'} />
              </div>
            )}
          </>
        )}
      </div>
      {!editing && (
        <div className="flex shrink-0 gap-1">
          <IconAction icon={Pencil} label={`Edit task: ${item.text}`} tooltip="Change this task" onClick={() => setEditing(true)} />
          <IconAction icon={Trash2} label={`Delete task: ${item.text}`} tooltip="Remove this task" onClick={() => onRemove(item.id)} tone="danger" />
        </div>
      )}
    </li>
  )
}

export default function DeliverablesChecklist({ items, onToggle, onEdit, onAdd, onRemove, onAcknowledge }) {
  const [newText, setNewText] = useState('')
  const done = items.filter((i) => i.done).length
  const pct = items.length ? Math.round((done / items.length) * 100) : 0

  function handleAdd(e) {
    e.preventDefault()
    const text = newText.trim()
    if (!text) return
    onAdd(text)
    setNewText('')
  }

  return (
    <SectionCard
      id="checklist"
      title="Deliverables checklist"
      icon={ListChecks}
      description="Tasks from the confirmed requirements, updated when client answers confirm more. Tick them off as you go."
      actions={<CopyButton getText={() => formatChecklist(items)} label="Copy checklist" title="Copy the checklist with its current progress" />}
    >
      <div className="flex items-center gap-3">
        <div className="h-2 flex-1 overflow-hidden rounded-full bg-slate-100" aria-hidden="true">
          <div className="h-full rounded-full bg-gradient-to-r from-teal-500 to-emerald-500 transition-all duration-500" style={{ width: `${pct}%` }} />
        </div>
        <p className="text-sm font-medium text-navy-900 tabular-nums" aria-live="polite">
          {done} of {items.length} completed
        </p>
      </div>

      {items.length === 0 ? (
        <p className="mt-4 rounded-xl border border-dashed border-slate-300 px-4 py-6 text-center text-sm text-slate-600">No tasks yet. Add one below.</p>
      ) : (
        <ul className="mt-4 space-y-2">
          {items.map((item) => (
            <ChecklistItem key={item.id} item={item} onToggle={onToggle} onEdit={onEdit} onRemove={onRemove} onAcknowledge={onAcknowledge} />
          ))}
        </ul>
      )}

      <form onSubmit={handleAdd} className="mt-4 flex flex-col gap-2 sm:flex-row">
        <label htmlFor="new-task" className="sr-only">New task</label>
        <input
          id="new-task"
          value={newText}
          onChange={(e) => setNewText(e.target.value)}
          placeholder="Add a task"
          className="min-h-10 min-w-0 flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-600 focus:ring-2 focus:ring-teal-600/20 focus:outline-none"
        />
        <Button type="submit" variant="secondary" icon={Plus} disabled={!newText.trim()}>Add task</Button>
      </form>
    </SectionCard>
  )
}
