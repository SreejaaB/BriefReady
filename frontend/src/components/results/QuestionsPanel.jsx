import { useState } from 'react'
import { Check, ChevronsDown, ChevronsUp, Equal, Link2, MessageCircleQuestion, Pencil, Plus, Trash2, Undo2, X } from 'lucide-react'
import SectionCard from '../common/SectionCard.jsx'
import CopyButton from '../common/CopyButton.jsx'
import SourceBadge from '../common/SourceBadge.jsx'
import Button from '../common/Button.jsx'
import IconAction from '../common/IconAction.jsx'
import { PRIORITY_META, PRIORITY_ORDER } from '../../utils/constants.js'
import { formatQuestions } from '../../utils/formatResult.js'

const PRIORITY_ICONS = { high: ChevronsUp, medium: Equal, low: ChevronsDown }
const GROUP_STYLE = {
  high: { dot: 'bg-red-600', text: 'text-red-800', hint: 'Affects scope, cost or deadline. Ask these first.' },
  medium: { dot: 'bg-amber-500', text: 'text-amber-900', hint: 'Needed before design and content work.' },
  low: { dot: 'bg-slate-400', text: 'text-slate-700', hint: 'Useful, but can wait.' },
}

function PrioritySelect({ id, value, onChange }) {
  return (
    <>
      <label htmlFor={id} className="sr-only">Priority</label>
      <select
        id={id}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="min-h-10 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm focus:border-teal-600 focus:ring-2 focus:ring-teal-600/20 focus:outline-none"
      >
        {PRIORITY_ORDER.map((p) => (
          <option key={p} value={p}>{PRIORITY_META[p].label}</option>
        ))}
      </select>
    </>
  )
}

function QuestionItem({ q, n, itemTitles, onSelect, onEdit, onRevert, onRemove }) {
  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState(q.question)
  const [priority, setPriority] = useState(q.priority)
  const edited = q.origin === 'generated' && (q.question !== q.originalQuestion || q.priority !== q.originalPriority)
  const related = (q.relatedIds || []).filter((id) => itemTitles[id])

  function save() {
    const text = draft.trim()
    if (text) onEdit(q.id, { question: text, priority })
    setEditing(false)
  }

  function startEdit() {
    setDraft(q.question)
    setPriority(q.priority)
    setEditing(true)
  }

  return (
    <li className="group/q flex gap-3 rounded-xl border border-slate-200/80 bg-white p-4 transition-shadow hover:shadow-card">
      <span className="flex size-7 shrink-0 items-center justify-center rounded-full bg-navy-950 text-xs font-semibold text-white tabular-nums" aria-hidden="true">{n}</span>
      <div className="min-w-0 flex-1">
        {editing ? (
          <form
            onSubmit={(e) => {
              e.preventDefault()
              save()
            }}
            className="space-y-2"
          >
            <label htmlFor={`q-edit-${q.id}`} className="text-xs font-medium text-slate-600">Edit question {n}</label>
            <textarea
              id={`q-edit-${q.id}`}
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={(e) => e.key === 'Escape' && setEditing(false)}
              rows={2}
              autoFocus
              className="block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm [field-sizing:content] focus:border-teal-600 focus:ring-2 focus:ring-teal-600/20 focus:outline-none"
            />
            <div className="flex flex-wrap items-center gap-2">
              <PrioritySelect id={`q-priority-${q.id}`} value={priority} onChange={setPriority} />
              <Button type="submit" variant="primary" size="sm" icon={Check}>Save</Button>
              <Button variant="secondary" size="sm" icon={X} onClick={() => setEditing(false)}>Cancel</Button>
            </div>
          </form>
        ) : (
          <>
            <p className="font-medium text-navy-950">{q.question}</p>
            {q.impact && <p className="mt-1 text-sm text-slate-600"><span className="font-medium text-slate-700">Why ask:</span> {q.impact}</p>}
            {related.length > 0 && (
              <p className="mt-2 flex flex-wrap items-center gap-1.5 text-xs text-slate-500">
                <Link2 className="size-3.5" aria-hidden="true" />
                <span>Related:</span>
                {related.map((id) => (
                  <button
                    key={id}
                    type="button"
                    onClick={() => onSelect(id, 'question')}
                    className="rounded-full bg-slate-100 px-2 py-0.5 font-medium text-navy-800 hover:bg-navy-100 focus-visible:outline-2 focus-visible:outline-teal-600"
                    title="Open this requirement"
                  >
                    {itemTitles[id]}
                  </button>
                ))}
              </p>
            )}
            {(edited || q.origin === 'user') && (
              <div className="mt-2 flex flex-wrap items-center gap-2">
                <SourceBadge edited={edited} added={q.origin === 'user'} />
                {edited && (
                  <Button variant="ghost" size="sm" icon={Undo2} onClick={() => onRevert(q.id)} aria-label={`Revert question ${n} to the generated text`}>
                    Revert
                  </Button>
                )}
              </div>
            )}
          </>
        )}
      </div>
      {!editing && (
        <div className="flex shrink-0 flex-col gap-1 sm:flex-row sm:items-start">
          <IconAction icon={Pencil} label={`Edit question ${n}`} tooltip="Change the wording or priority" onClick={startEdit} />
          <IconAction icon={Trash2} label={`Delete question ${n}`} tooltip="Remove this question from the list" onClick={() => onRemove(q.id)} tone="danger" />
        </div>
      )}
    </li>
  )
}

export default function QuestionsPanel({ questions, itemTitles, onSelect, onEdit, onRevert, onAdd, onRemove }) {
  const [newText, setNewText] = useState('')
  const [newPriority, setNewPriority] = useState('medium')
  const ordered = PRIORITY_ORDER.flatMap((p) => questions.filter((q) => q.priority === p))
  const numbers = new Map(ordered.map((q, i) => [q.id, i + 1]))

  function handleAdd(e) {
    e.preventDefault()
    const text = newText.trim()
    if (!text) return
    onAdd(text, newPriority)
    setNewText('')
  }

  return (
    <SectionCard
      id="questions"
      title="Questions for your client"
      icon={MessageCircleQuestion}
      description="Most important first. Edit them, then copy and send them to your client."
      actions={<CopyButton getText={() => formatQuestions(questions)} label="Copy questions" title="Copy the current list, including your edits" />}
    >
      <div className="space-y-6">
        {questions.length === 0 && (
          <p className="rounded-xl border border-dashed border-slate-300 px-4 py-6 text-center text-sm text-slate-600" data-testid="no-questions">
            No clarification questions needed: nothing material is unclear, missing or conflicting. You can still add your own below.
          </p>
        )}
        {PRIORITY_ORDER.map((p) => {
          const group = questions.filter((q) => q.priority === p)
          if (!group.length) return null
          const Icon = PRIORITY_ICONS[p]
          return (
            <div key={p}>
              <h3 className={`flex items-center gap-2 text-sm font-semibold ${GROUP_STYLE[p].text}`}>
                <span className={`size-2 rounded-full ${GROUP_STYLE[p].dot}`} aria-hidden="true" />
                <Icon className="size-4" aria-hidden="true" />
                {PRIORITY_META[p].label} ({group.length})
              </h3>
              <p className="mt-0.5 mb-2 text-xs text-slate-500">{GROUP_STYLE[p].hint}</p>
              <ol className="space-y-2">
                {group.map((q) => (
                  <QuestionItem key={q.id} q={q} n={numbers.get(q.id)} itemTitles={itemTitles} onSelect={onSelect} onEdit={onEdit} onRevert={onRevert} onRemove={onRemove} />
                ))}
              </ol>
            </div>
          )
        })}
      </div>

      <form onSubmit={handleAdd} className="mt-6 rounded-xl bg-slate-50 p-3 ring-1 ring-slate-200 ring-inset">
        <label htmlFor="new-question" className="text-sm font-medium text-navy-950">Add your own question</label>
        <div className="mt-2 flex flex-col gap-2 sm:flex-row">
          <input
            id="new-question"
            value={newText}
            onChange={(e) => setNewText(e.target.value)}
            placeholder="e.g. Do you need the site in more than one language?"
            className="min-h-10 min-w-0 flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-teal-600 focus:ring-2 focus:ring-teal-600/20 focus:outline-none"
          />
          <PrioritySelect id="new-question-priority" value={newPriority} onChange={setNewPriority} />
          <Button type="submit" variant="primary" icon={Plus} disabled={!newText.trim()}>Add question</Button>
        </div>
      </form>
    </SectionCard>
  )
}
