// Client side of the clarification workflow. Pure functions, so they can be unit-tested without a browser.
//
// The analysis from /api/analyze (the "base") is never changed. Answers are kept separately; the
// server rebuilds the current analysis from the base and the applied answers on every change, so
// revising or removing an answer never leaves an outdated decision behind.

export const MAX_ANSWER_CHARS = 2000
export const MAX_ANSWERS_PER_APPLY = 8

let nextAnswer = 1
export function newAnswerId(questionId) {
  return `a${nextAnswer++}-${String(questionId).slice(0, 30)}`
}

/** A question can take an answer only when it is linked to at least one requirement or conflict. */
export function isAnswerable(question) {
  return Array.isArray(question?.relatedIds) && question.relatedIds.length > 0
}

/** Why an answer cannot be applied, or null. */
export function answerProblem(text) {
  if (typeof text !== 'string' || !text.trim()) return 'Type or paste the client’s answer first.'
  if (text.length > MAX_ANSWER_CHARS) return `The answer is too long (limit ${MAX_ANSWER_CHARS.toLocaleString()} characters).`
  return null
}

/** The applied answer for a question, if any. */
export function appliedFor(applied, questionId) {
  return applied.find((a) => a.questionId === questionId) || null
}

/**
 * Status of one question in the Clarify tab:
 * - unanswered: nothing typed
 * - draft: an answer is typed but not applied (or differs from the applied one)
 * - resolved: the applied answer settled every item the question was about
 * - partial: it settled some of them
 * - needs_clarification: it settled none; a follow-up question asks again
 */
export function questionStatus(questionId, drafts, applied, outcomes) {
  const entry = appliedFor(applied, questionId)
  const draft = drafts[questionId]
  if (entry && (draft === undefined || draft.trim() === entry.answer.trim())) {
    return outcomes[entry.answerId]?.status || 'needs_clarification'
  }
  if (draft && draft.trim()) return 'draft'
  return entry ? outcomes[entry.answerId]?.status || 'needs_clarification' : 'unanswered'
}

/** Pending answers to send: typed, valid, and different from what is already applied. */
export function pendingAnswers(questions, drafts, applied, questionIds = null) {
  const out = []
  for (const q of questions) {
    if (questionIds && !questionIds.includes(q.id)) continue
    if (!isAnswerable(q)) continue
    const text = drafts[q.id]
    if (answerProblem(text)) continue
    const current = appliedFor(applied, q.id)
    if (current && current.answer.trim() === text.trim()) continue // same answer again: nothing to do
    out.push({ answerId: newAnswerId(q.id), questionId: q.id, question: q.question, relatedIds: q.relatedIds, answer: text.trim() })
  }
  return out.slice(0, MAX_ANSWERS_PER_APPLY)
}

/** Body for POST /api/clarify. The request is sent exactly as it was analysed. */
export function buildClarifyBody(request, base, applied, pending) {
  return {
    request,
    analysis: stripProvenance(base),
    applied: applied.map(({ answerId, questionId, question, relatedIds, answer, judgement }) => ({
      answerId, questionId, question, relatedIds, answer, judgement,
    })),
    pending,
  }
}

const SECTION_KEYS = ['projectTitle', 'requirements', 'conflicts', 'completeness', 'questions', 'brief', 'checklist', 'validation']
function stripProvenance(analysis) {
  return Object.fromEntries(SECTION_KEYS.filter((k) => k in analysis).map((k) => [k, analysis[k]]))
}

/** The current analysis: the server's rebuilt sections with the base's provider details. */
export function currentAnalysis(base, rebuilt) {
  return { ...base, ...rebuilt }
}

/** Progress across every question that was asked: answered and resolved vs still open. */
export function clarificationProgress(baseQuestions, currentQuestions, applied, outcomes) {
  const asked = new Map()
  for (const q of baseQuestions) asked.set(q.id, q)
  for (const q of currentQuestions) if (!asked.has(q.id) && !q.followUpOf) asked.set(q.id, q)
  const openIds = new Set(currentQuestions.map((q) => q.id))
  let resolved = 0
  let settledElsewhere = 0
  for (const id of asked.keys()) {
    if (openIds.has(id)) continue
    const entry = appliedFor(applied, id)
    if (entry && outcomes[entry.answerId]?.status === 'resolved') resolved += 1
    else if (!entry || chainResolved(id, applied, outcomes, openIds)) settledElsewhere += 1
  }
  const total = asked.size
  const done = resolved + settledElsewhere
  return { total, resolved, settledElsewhere, open: total - done, percent: total ? Math.round((done / total) * 100) : 100 }
}

// An answered question whose follow-up (or its follow-up...) was resolved.
function chainResolved(questionId, applied, outcomes, openIds) {
  let id = `${questionId}-f`
  for (let i = 0; i < 6; i += 1) {
    if (openIds.has(id)) return false
    const entry = appliedFor(applied, id)
    if (!entry) return true // the follow-up is gone without an answer: settled by another answer
    if (outcomes[entry.answerId]?.status === 'resolved') return true
    id = `${id}-f`
  }
  return false
}

/** Questions from the base that left the list without an answer of their own (settled by another answer). */
export function settledQuestions(baseQuestions, currentQuestions, applied) {
  const open = new Set(currentQuestions.map((q) => q.id))
  return baseQuestions.filter((q) => !open.has(q.id) && !appliedFor(applied, q.id))
}

/** One short sentence describing what applying answers did, for the live region. */
export function describeOutcome(entries, outcomes) {
  let confirmed = 0
  let open = 0
  let followUps = 0
  for (const e of entries) {
    const o = outcomes[e.answerId]
    if (!o) continue
    confirmed += o.targets.filter((t) => t.outcome === 'resolved').length
    open += o.targets.filter((t) => !['resolved', 'already_resolved'].includes(t.outcome)).length
    if (o.followUp) followUps += 1
  }
  const parts = []
  if (confirmed) parts.push(`${confirmed} requirement${confirmed === 1 ? '' : 's'} confirmed`)
  if (open) parts.push(`${open} still need${open === 1 ? 's' : ''} clarification`)
  if (followUps) parts.push(`${followUps} follow-up question${followUps === 1 ? '' : 's'} added`)
  if (!parts.length) return 'Answer checked. Nothing changed: the points it is about were already confirmed.'
  return `Answer${entries.length === 1 ? '' : 's'} applied: ${parts.join(', ')}.`
}

// ---------------------------------------------------------------- keeping the user's edits
/**
 * Merge an updated analysis into the user's editable copy of the brief, checklist and questions.
 *
 * - Untouched content takes the new generated text.
 * - Edited brief sections keep the user's text; if the generated text changed underneath, the
 *   section is flagged (staleEdit) so the user can take the update or keep their edit.
 * - Ticked or edited tasks keep their state; a task whose requirement changed is flagged (changed),
 *   and one that is no longer backed by a confirmed requirement is kept but flagged (outOfScope)
 *   instead of disappearing. Untouched tasks that are no longer backed are removed.
 * - Questions the user edited keep their wording and priority; questions they deleted stay deleted;
 *   questions they added are never touched.
 */
export function mergeEditorState(prev, analysis) {
  const prevBrief = new Map(prev.brief.map((f) => [f.id, f]))
  const brief = analysis.brief.map((f) => {
    const old = prevBrief.get(f.id)
    if (!old || old.value === old.original) return { ...f, original: f.value }
    if (old.original === f.value) return { ...old, label: f.label }
    return { ...old, label: f.label, original: f.value, staleEdit: true }
  })
  for (const old of prev.brief) {
    if (!analysis.brief.some((f) => f.id === old.id) && old.value !== old.original) {
      brief.push({ ...old, original: '', staleEdit: true, removed: true })
    }
  }

  const prevTasks = new Map(prev.checklist.map((i) => [i.id, i]))
  const checklist = []
  for (const t of analysis.checklist) {
    const old = prevTasks.get(t.id)
    if (prev.deletedTasks?.includes(t.id)) continue
    if (!old) {
      checklist.push({ ...t, done: false, origin: 'generated', originalText: t.text })
      continue
    }
    const edited = old.text !== old.originalText
    const changed = old.originalText !== t.text || String(old.requirementIds) !== String(t.requirementIds)
    checklist.push({
      ...old,
      requirementIds: t.requirementIds,
      text: edited ? old.text : t.text,
      originalText: t.text,
      outOfScope: false,
      changed: (changed && (edited || old.done)) || Boolean(old.changed),
    })
  }
  for (const old of prev.checklist) {
    if (old.origin !== 'generated' || analysis.checklist.some((t) => t.id === old.id)) continue
    if (old.done || old.text !== old.originalText) checklist.push({ ...old, outOfScope: true })
  }
  checklist.push(...prev.checklist.filter((i) => i.origin === 'user'))

  const prevQuestions = new Map(prev.questions.map((q) => [q.id, q]))
  const deleted = new Set(prev.deletedQuestions || [])
  const questions = []
  for (const q of analysis.questions) {
    if (deleted.has(q.id)) continue
    const old = prevQuestions.get(q.id)
    if (!old) {
      questions.push({ ...q, origin: 'generated', originalQuestion: q.question, originalPriority: q.priority })
      continue
    }
    const textEdited = old.question !== old.originalQuestion
    const priorityEdited = old.priority !== old.originalPriority
    questions.push({
      ...q,
      origin: 'generated',
      question: textEdited ? old.question : q.question,
      priority: priorityEdited ? old.priority : q.priority,
      originalQuestion: q.question,
      originalPriority: q.priority,
    })
  }
  questions.push(...prev.questions.filter((q) => q.origin === 'user'))
  return { ...prev, brief, checklist, questions }
}
