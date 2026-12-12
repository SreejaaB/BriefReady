import { useState } from 'react'
import {
  Check, CheckCheck, ChevronsDown, ChevronsUp, CircleCheck, CircleHelp, CornerDownRight, Equal, Link2, LoaderCircle,
  MessageCircleQuestion, MessageSquareReply, Pencil, Plus, RotateCcw, Trash2, TriangleAlert, Undo2, X,
} from 'lucide-react'
import SectionCard from '../common/SectionCard.jsx'
import CopyButton from '../common/CopyButton.jsx'
import SourceBadge from '../common/SourceBadge.jsx'
import Button from '../common/Button.jsx'
import IconAction from '../common/IconAction.jsx'
import ConfirmDialog from '../common/ConfirmDialog.jsx'
import { Badge } from '../common/Badge.jsx'
import { PRIORITY_META, PRIORITY_ORDER } from '../../utils/constants.js'
import { formatQuestions } from '../../utils/formatResult.js'
import { MAX_ANSWER_CHARS, answerProblem, appliedFor, isAnswerable, questionStatus } from '../../utils/clarification.js'

const PRIORITY_ICONS = { high: ChevronsUp, medium: Equal, low: ChevronsDown }
const GROUP_STYLE = {
  high: { dot: 'bg-red-600', text: 'text-red-800', hint: 'Affects scope, cost or deadline. Ask these first.' },
  medium: { dot: 'bg-amber-500', text: 'text-amber-900', hint: 'Needed before design and content work.' },
  low: { dot: 'bg-slate-400', text: 'text-slate-700', hint: 'Useful, but can wait.' },
}

// Status of a question's answer, always shown as text and icon, never colour alone.
const ANSWER_STATUS = {
  unanswered: { label: 'Unanswered', icon: CircleHelp, className: 'bg-slate-50 text-slate-700 ring-slate-300' },
  draft: { label: 'Answer not applied yet', icon: Pencil, className: 'bg-navy-50 text-navy-800 ring-navy-200' },
  checking: { label: 'Checking answer…', icon: LoaderCircle, className: 'bg-navy-50 text-navy-800 ring-navy-200' },
  resolved: { label: 'Resolved', icon: CircleCheck, className: 'bg-teal-50 text-teal-800 ring-teal-600/30' },
  partial: { label: 'Partly resolved', icon: CircleHelp, className: 'bg-amber-50 text-amber-900 ring-amber-600/40' },
  needs_clarification: { label: 'Needs further clarification', icon: TriangleAlert, className: 'bg-amber-50 text-amber-900 ring-amber-600/40' },
}

function StatusBadge({ status }) {
  const meta = ANSWER_STATUS[status] || ANSWER_STATUS.unanswered
  return (
    <Badge className={meta.className} icon={meta.icon}>
      {meta.label}
    </Badge>
  )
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

// The answer box under a question. "Apply answer" sends it to be checked; nothing changes until the
// check succeeds, and the typed text is kept if it fails.
function AnswerBox({ id, label, value, onChange, onApply, onCancel, busy, checking, disabledReason, applyLabel = 'Apply answer', autoFocus = false }) {
  const problem = answerProblem(value || '')
  const tooLong = (value || '').length > MAX_ANSWER_CHARS
  const hintId = `${id}-hint`
  return (
    <div className="mt-3 rounded-xl bg-slate-50 p-3 ring-1 ring-slate-200 ring-inset">
      <label htmlFor={id} className="flex items-center gap-1.5 text-xs font-semibold text-navy-900">
        <MessageSquareReply className="size-3.5 text-teal-700" aria-hidden="true" />
        {label}
      </label>
      <textarea
        id={id}
        value={value || ''}
        onChange={(e) => onChange(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === 'Enter' && (e.ctrlKey || e.metaKey) && !problem && !busy) {
            e.preventDefault()
            onApply()
          }
        }}
        rows={2}
        autoFocus={autoFocus}
        placeholder="Paste or type what your client replied…"
        aria-describedby={hintId}
        aria-invalid={tooLong || undefined}
        disabled={checking}
        className="mt-1.5 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm [field-sizing:content] focus:border-teal-600 focus:ring-2 focus:ring-teal-600/20 focus:outline-none disabled:bg-slate-100"
      />
      <div className="mt-2 flex flex-wrap items-center gap-2">
        <Button
          variant="primary"
          size="sm"
          icon={checking ? LoaderCircle : Check}
          onClick={onApply}
          disabled={Boolean(problem) || busy || Boolean(disabledReason)}
          aria-describedby={hintId}
          className={checking ? '[&>svg]:animate-spin' : ''}
        >
          {checking ? 'Checking…' : applyLabel}
        </Button>
        {onCancel && (
          <Button variant="ghost" size="sm" icon={X} onClick={onCancel} disabled={checking}>
            Cancel
          </Button>
        )}
        <p id={hintId} className={`text-xs ${tooLong ? 'text-red-800' : 'text-slate-500'}`}>
          {tooLong
            ? `Too long: ${(value || '').length.toLocaleString()} of ${MAX_ANSWER_CHARS.toLocaleString()} characters.`
            : disabledReason || 'BriefReady checks the answer before anything changes.'}
        </p>
      </div>
    </div>
  )
}

function QuestionItem({ q, n, itemTitles, onSelect, onEdit, onRevert, onRemove, clar, followUpSource }) {
  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState(q.question)
  const [priority, setPriority] = useState(q.priority)
  const edited = q.origin === 'generated' && (q.question !== q.originalQuestion || q.priority !== q.originalPriority)
  const related = (q.relatedIds || []).filter((id) => itemTitles[id])
  const checking = Boolean(clar.busy?.questionIds?.includes(q.id))
  const status = checking ? 'checking' : questionStatus(q.id, clar.drafts, clar.applied, clar.outcomes)
  const answerable = isAnswerable(q)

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
    <li id={`question-${q.id}`} tabIndex={-1} className="group/q flex scroll-mt-32 gap-3 rounded-xl border border-slate-200/80 bg-white p-4 transition-shadow hover:shadow-card focus:outline-none">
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
            {followUpSource && (
              <p className="mb-1 flex items-center gap-1 text-xs font-medium text-amber-900">
                <CornerDownRight className="size-3.5" aria-hidden="true" />
                Follow-up: the client’s answer to “{followUpSource.question}” did not settle this yet.
              </p>
            )}
            <div className="flex flex-wrap items-start gap-2">
              <p className="min-w-0 flex-1 basis-56 font-medium text-navy-950">{q.question}</p>
              {answerable && <StatusBadge status={status} />}
            </div>
            {q.impact && <p className="mt-1 text-sm text-slate-600"><span className="font-medium text-slate-700">Why ask:</span> {q.impact}</p>}
            {q.priorityReason && (
              <p className="mt-0.5 text-xs text-slate-500" data-testid="priority-reason">
                <span className="font-medium text-slate-600">Why this priority:</span> {q.priorityReason}
              </p>
            )}
            {followUpSource?.outcome && (
              <div className="mt-2 rounded-lg bg-amber-50/70 px-3 py-2 text-sm text-amber-950 ring-1 ring-amber-600/20 ring-inset">
                <p><span className="font-medium">Previous answer:</span> “{followUpSource.answer}”</p>
                {followUpSource.outcome.targets
                  .filter((t) => !['resolved', 'already_resolved'].includes(t.outcome))
                  .map((t) => (
                    <p key={t.targetId} className="mt-0.5 text-xs">{t.title}: {t.reason}</p>
                  ))}
              </div>
            )}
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
            {answerable ? (
              <AnswerBox
                id={`answer-${q.id}`}
                label={`Client’s answer to question ${n}`}
                value={clar.drafts[q.id]}
                onChange={(text) => clar.setDraft(q.id, text)}
                onApply={() => clar.apply([q])}
                busy={Boolean(clar.busy)}
                checking={checking}
              />
            ) : (
              <p className="mt-3 text-xs text-slate-500">
                This question is not linked to a requirement, so an answer cannot update the analysis. Record the answer in the brief instead.
              </p>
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

// One applied answer: what the client said, and what it changed.
function AnsweredItem({ entry, outcome, itemTitles, onSelect, clar, onRemoveAnswer }) {
  const editing = clar.drafts[entry.questionId] !== undefined
  const checking = Boolean(clar.busy?.questionIds?.includes(entry.questionId))
  const status = outcome?.status || 'needs_clarification'
  const asQuestion = { id: entry.questionId, question: entry.question, relatedIds: entry.relatedIds }
  return (
    <li id={`answered-${entry.questionId}`} tabIndex={-1} className="scroll-mt-32 rounded-xl border border-slate-200/80 bg-white p-4 focus:outline-none" data-testid="answered-question">
      <div className="flex flex-wrap items-start gap-2">
        <p className="min-w-0 flex-1 basis-56 font-medium text-navy-950">{entry.question}</p>
        <StatusBadge status={checking ? 'checking' : status} />
      </div>
      <p className="mt-2 rounded-lg bg-slate-50 px-3 py-2 text-sm text-slate-900 ring-1 ring-slate-200/70 ring-inset">
        <span className="block text-xs font-semibold text-slate-500">Client’s answer (kept separately from the original request)</span>
        <q>{entry.answer}</q>
      </p>
      {outcome && (
        <ul className="mt-2 space-y-1 text-sm" aria-label="What this answer changed">
          {outcome.targets.map((t) => (
            <li key={t.targetId} className="flex items-start gap-1.5">
              {t.outcome === 'resolved' || t.outcome === 'already_resolved' ? (
                <CircleCheck className="mt-0.5 size-4 shrink-0 text-teal-700" aria-hidden="true" />
              ) : (
                <TriangleAlert className="mt-0.5 size-4 shrink-0 text-amber-700" aria-hidden="true" />
              )}
              <span className="min-w-0">
                {t.outcome === 'resolved' && <>Confirmed: </>}
                {t.outcome === 'already_resolved' && <>Already confirmed: </>}
                {!['resolved', 'already_resolved'].includes(t.outcome) && <>Still open: </>}
                {itemTitles[t.itemId || t.targetId] ? (
                  <button
                    type="button"
                    onClick={() => onSelect(t.itemId || t.targetId, 'question')}
                    className="font-medium text-navy-800 underline decoration-navy-300 underline-offset-2 hover:decoration-navy-700 focus-visible:outline-2 focus-visible:outline-teal-600"
                  >
                    {itemTitles[t.itemId || t.targetId]}
                  </button>
                ) : (
                  <span className="font-medium">{t.title}</span>
                )}
                {t.reason && t.outcome !== 'resolved' && <span className="text-slate-600">. {t.reason}</span>}
              </span>
            </li>
          ))}
          {outcome.followUp && (
            <li className="flex items-start gap-1.5 text-slate-600">
              <CornerDownRight className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
              A follow-up question was added above.
            </li>
          )}
        </ul>
      )}
      {editing ? (
        <AnswerBox
          id={`revise-${entry.questionId}`}
          label="Revised answer"
          value={clar.drafts[entry.questionId]}
          onChange={(text) => clar.setDraft(entry.questionId, text)}
          onApply={() => clar.apply([asQuestion])}
          onCancel={() => clar.cancelEdit(entry.questionId)}
          busy={Boolean(clar.busy)}
          checking={checking}
          applyLabel="Apply revised answer"
          autoFocus
          disabledReason={(clar.drafts[entry.questionId] || '').trim() === entry.answer.trim() ? 'Change the answer to apply a revision.' : null}
        />
      ) : (
        <div className="mt-3 flex flex-wrap gap-2">
          <Button variant="secondary" size="sm" icon={Pencil} onClick={() => clar.editAnswer(entry.questionId)} disabled={Boolean(clar.busy)}>
            Edit answer
          </Button>
          <Button variant="ghost" size="sm" icon={Trash2} onClick={() => onRemoveAnswer(entry)} disabled={Boolean(clar.busy)}>
            Remove answer
          </Button>
        </div>
      )}
    </li>
  )
}

export default function QuestionsPanel({ questions, itemTitles, onSelect, onEdit, onRevert, onAdd, onRemove, clar, progress, settled }) {
  const [newText, setNewText] = useState('')
  const [newPriority, setNewPriority] = useState('medium')
  const [confirm, setConfirm] = useState(null) // { kind: 'delete' | 'remove', id, entry }
  const ordered = PRIORITY_ORDER.flatMap((p) => questions.filter((q) => q.priority === p))
  const numbers = new Map(ordered.map((q, i) => [q.id, i + 1]))
  const ready = questions.filter((q) => isAnswerable(q) && !answerProblem(clar.drafts[q.id] || '') &&
    (clar.drafts[q.id] || '').trim() !== (appliedFor(clar.applied, q.id)?.answer || '').trim())
  const answered = clar.applied
  const byAnswer = new Map(answered.map((a) => [a.questionId, a]))

  function handleAdd(e) {
    e.preventDefault()
    const text = newText.trim()
    if (!text) return
    onAdd(text, newPriority)
    setNewText('')
  }

  function requestDelete(id) {
    if ((clar.drafts[id] || '').trim()) setConfirm({ kind: 'delete', id })
    else onRemove(id)
  }

  function retry() {
    const ids = clar.error?.questionIds || []
    clar.dismissError()
    if (clar.error?.kind === 'remove') clar.removeAnswer(ids[0])
    else clar.apply([...questions, ...answered.map((a) => ({ id: a.questionId, question: a.question, relatedIds: a.relatedIds }))], ids)
  }

  return (
    <SectionCard
      id="questions"
      title="Questions for your client"
      icon={MessageCircleQuestion}
      description="Most important first. Edit them, then copy and send them to your client. When they reply, add each answer under its question."
      actions={<CopyButton getText={() => formatQuestions(questions)} label="Copy questions" title="Copy the current list, including your edits" />}
    >
      <div className="mb-5 rounded-xl border border-teal-200 bg-teal-50/50 p-4" data-testid="clarify-progress">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="text-sm font-semibold text-navy-950">
            Clarification progress: {progress.total - progress.open} of {progress.total} question{progress.total === 1 ? '' : 's'} settled
          </p>
          <span className="text-sm font-medium text-teal-800 tabular-nums">{progress.percent}%</span>
        </div>
        <div className="mt-2 h-2 overflow-hidden rounded-full bg-white ring-1 ring-teal-100" role="progressbar" aria-label="Clarification progress" aria-valuemin={0} aria-valuemax={100} aria-valuenow={progress.percent}>
          <div className="h-full rounded-full bg-teal-600 transition-all duration-500" style={{ width: `${progress.percent}%` }} />
        </div>
        <p className="mt-3 text-sm text-slate-700">
          <strong className="font-semibold text-navy-950">Got replies from your client?</strong> Paste each answer under its question and select{' '}
          <strong className="font-semibold">Apply answer</strong>. BriefReady checks whether the answer really settles the point. Only clear, specific
          answers move a requirement to Confirmed and update the overview, brief and checklist; vague or contradictory answers stay open with a
          follow-up question. Your original request is never changed.
        </p>
        <p className="mt-1 text-xs text-slate-500">Answers are kept only in this browser tab: refreshing the page or starting a new request clears them.</p>
      </div>

      <div aria-live="polite" className="sr-only">{clar.busy ? 'Checking the answer…' : clar.notice?.text || ''}</div>
      {clar.notice && !clar.busy && !clar.error && (
        <p className="mb-4 flex items-start gap-2 rounded-lg bg-teal-50 px-3 py-2 text-sm text-teal-900 ring-1 ring-teal-600/30 ring-inset" data-testid="clarify-notice">
          <CircleCheck className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
          {clar.notice.text}
        </p>
      )}
      {clar.error && (
        <div role="alert" className="mb-4 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-900 ring-1 ring-red-600/30 ring-inset" data-testid="clarify-error">
          <p className="flex items-start gap-2">
            <TriangleAlert className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
            <span>
              <span className="font-semibold">{clar.error.kind === 'remove' ? 'The answer could not be removed.' : 'Your answer could not be checked.'}</span>{' '}
              {clar.error.message} Nothing was changed and your typed answers are kept.
            </span>
          </p>
          <div className="mt-2 flex gap-2">
            {clar.error.retryable && <Button variant="secondary" size="sm" icon={RotateCcw} onClick={retry}>Try again</Button>}
            <Button variant="ghost" size="sm" onClick={clar.dismissError}>Dismiss</Button>
          </div>
        </div>
      )}

      {ready.length > 1 && (
        <div className="mb-4 flex flex-wrap items-center gap-2">
          <Button variant="primary" icon={CheckCheck} onClick={() => clar.apply(questions, ready.map((q) => q.id))} disabled={Boolean(clar.busy)}>
            Apply all typed answers ({Math.min(ready.length, 8)})
          </Button>
          <span className="text-xs text-slate-500">Checks every typed answer at once{ready.length > 8 ? ' (8 at a time)' : ''}.</span>
        </div>
      )}

      <div className="space-y-6">
        {questions.length === 0 && (
          <p className="rounded-xl border border-dashed border-slate-300 px-4 py-6 text-center text-sm text-slate-600" data-testid="no-questions">
            {answered.length
              ? 'No open questions: every point you asked about is settled. You can still add your own below.'
              : 'No clarification questions needed: nothing material is unclear, missing or conflicting. You can still add your own below.'}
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
                {group.map((q) => {
                  const source = q.followUpOf ? byAnswer.get(q.followUpOf) : null
                  return (
                    <QuestionItem
                      key={q.id}
                      q={q}
                      n={numbers.get(q.id)}
                      itemTitles={itemTitles}
                      onSelect={onSelect}
                      onEdit={onEdit}
                      onRevert={onRevert}
                      onRemove={requestDelete}
                      clar={clar}
                      followUpSource={source ? { ...source, outcome: clar.outcomes[source.answerId] } : null}
                    />
                  )
                })}
              </ol>
            </div>
          )
        })}
      </div>

      {(answered.length > 0 || settled.length > 0) && (
        <section className="mt-8" aria-labelledby="answered-heading">
          <h3 id="answered-heading" className="flex items-center gap-2 text-sm font-semibold text-teal-900">
            <CircleCheck className="size-4" aria-hidden="true" />
            Answered ({answered.length})
          </h3>
          <p className="mt-0.5 mb-2 text-xs text-slate-500">
            Each answer is stored with its question. Edit an answer to apply a revision, or remove it to undo what it confirmed.
          </p>
          <ol className="space-y-2">
            {answered.map((entry) => (
              <AnsweredItem
                key={entry.answerId}
                entry={entry}
                outcome={clar.outcomes[entry.answerId]}
                itemTitles={itemTitles}
                onSelect={onSelect}
                clar={clar}
                onRemoveAnswer={(e) => setConfirm({ kind: 'remove', id: e.questionId, entry: e })}
              />
            ))}
          </ol>
          {settled.length > 0 && (
            <div className="mt-3 rounded-xl bg-slate-50 px-4 py-3 text-sm text-slate-700 ring-1 ring-slate-200 ring-inset">
              <p className="font-medium text-navy-950">Settled by another answer</p>
              <ul className="mt-1 list-disc pl-5">
                {settled.map((q) => <li key={q.id}>{q.question}</li>)}
              </ul>
            </div>
          )}
        </section>
      )}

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

      <ConfirmDialog
        open={confirm?.kind === 'delete'}
        title="Delete this question?"
        message="You typed an answer to this question that has not been applied. Deleting the question discards that answer."
        confirmLabel="Delete question and answer"
        cancelLabel="Keep it"
        onCancel={() => setConfirm(null)}
        onConfirm={() => {
          clar.cancelEdit(confirm.id)
          onRemove(confirm.id)
          setConfirm(null)
        }}
      />
      <ConfirmDialog
        open={confirm?.kind === 'remove'}
        title="Remove this answer?"
        message="Everything this answer confirmed becomes open again, and the brief, checklist and scores are updated. Answers to its follow-up questions are removed too. The original request is not affected."
        confirmLabel="Remove answer"
        cancelLabel="Keep answer"
        onCancel={() => setConfirm(null)}
        onConfirm={() => {
          const id = confirm.id
          setConfirm(null)
          clar.removeAnswer(id)
        }}
      />
    </SectionCard>
  )
}
