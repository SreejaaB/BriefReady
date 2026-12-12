import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  MAX_ANSWERS_PER_APPLY, answerProblem, buildClarifyBody, clarificationProgress, currentAnalysis, describeOutcome,
  isAnswerable, mergeEditorState, pendingAnswers, questionStatus, settledQuestions,
} from '../utils/clarification.js'
import { buildHighlights, segmentText } from '../utils/evidence.js'
import { formatFullResult, formatRequirements } from '../utils/formatResult.js'
import { postClarify } from '../services/api.js'

const REQUEST = 'Hi!  We need a bakery website.\n\nOur budget is limited.   Launch ASAP.'

const BASE = {
  source: 'ai',
  provider: 'gemini',
  model: 'gemini-test',
  projectTitle: 'Bakery website',
  requirements: [
    { id: 'c1', status: 'confirmed', category: 'goal', title: 'Bakery website', detail: '', evidence: ['We need a bakery website'] },
    { id: 'u1', status: 'unclear', category: 'budget', title: 'Budget', detail: '', evidence: ['Our budget is limited'] },
    { id: 'u2', status: 'unclear', category: 'timeline', title: 'Deadline', detail: '', evidence: ['Launch ASAP'] },
  ],
  conflicts: [],
  completeness: [],
  questions: [
    { id: 'q1', priority: 'high', question: 'What is your budget?', impact: '', relatedIds: ['u1'] },
    { id: 'q2', priority: 'high', question: 'When should it launch?', impact: '', relatedIds: ['u2'] },
  ],
  brief: [
    { id: 'overview', label: 'Project overview', value: '• Bakery website' },
    { id: 'budget', label: 'Budget', value: 'To be confirmed' },
  ],
  checklist: [{ id: 'd1', text: 'Deliver: Bakery website', requirementIds: ['c1'] }],
  validation: {},
}

function editorState(base = BASE) {
  return {
    brief: base.brief.map((f) => ({ ...f, original: f.value })),
    checklist: base.checklist.map((i) => ({ ...i, done: false, origin: 'generated', originalText: i.text })),
    questions: base.questions.map((q) => ({ ...q, origin: 'generated', originalQuestion: q.question, originalPriority: q.priority })),
    removedGenerated: 0,
    deletedQuestions: [],
    deletedTasks: [],
  }
}

// The analysis after "Our total budget is ₹60,000." resolved u1.
const UPDATED = {
  ...BASE,
  requirements: [
    BASE.requirements[0],
    {
      id: 'u1', status: 'confirmed', category: 'budget', title: 'Budget of ₹60,000', detail: '', evidence: [],
      originalEvidence: ['Our budget is limited'],
      clarification: { answerId: 'a1', questionId: 'q1', question: 'What is your budget?', quotes: ['Our total budget is ₹60,000'], outcome: 'resolved' },
    },
    BASE.requirements[2],
  ],
  questions: [BASE.questions[1]],
  brief: [BASE.brief[0], { id: 'budget', label: 'Budget', value: '• Budget of ₹60,000: client answer: “Our total budget is ₹60,000”' }],
  checklist: [...BASE.checklist, { id: 'd-u1', text: 'Plan and price the work within the agreed budget: Budget of ₹60,000', requirementIds: ['u1'] }],
}

const APPLIED = [{ answerId: 'a1', questionId: 'q1', question: 'What is your budget?', relatedIds: ['u1'], answer: 'Our total budget is ₹60,000.', judgement: { targets: [] } }]
const OUTCOMES = { a1: { status: 'resolved', targets: [{ targetId: 'u1', title: 'Budget of ₹60,000', outcome: 'resolved', itemId: 'u1' }], followUp: null } }

describe('answers before they are applied', () => {
  it('refuses empty, whitespace-only and overlong answers', () => {
    expect(answerProblem('')).toMatch(/Type or paste/)
    expect(answerProblem('   \n\t')).toMatch(/Type or paste/)
    expect(answerProblem('x'.repeat(2001))).toMatch(/too long/)
    expect(answerProblem('₹60,000')).toBeNull()
  })

  it('only sends typed answers, and never the same applied answer twice', () => {
    const drafts = { q1: '  Our total budget is ₹60,000.  ', q2: '   ' }
    const first = pendingAnswers(BASE.questions, drafts, [])
    expect(first).toHaveLength(1)
    expect(first[0]).toMatchObject({ questionId: 'q1', relatedIds: ['u1'], answer: 'Our total budget is ₹60,000.' })
    // Same text as the applied answer: nothing to send (a repeated click cannot duplicate anything).
    expect(pendingAnswers(BASE.questions, drafts, APPLIED)).toEqual([])
    // A changed answer is a revision and is sent.
    expect(pendingAnswers(BASE.questions, { q1: 'The budget is ₹75,000.' }, APPLIED)).toHaveLength(1)
  })

  it('skips questions that are not linked to a requirement and caps a batch', () => {
    const user = { id: 'user-q1', question: 'Anything else?', relatedIds: [] }
    expect(isAnswerable(user)).toBe(false)
    expect(pendingAnswers([user], { 'user-q1': 'No' }, [])).toEqual([])
    const many = Array.from({ length: 12 }, (_, i) => ({ id: `q${i}`, question: 'Q', relatedIds: ['u1'] }))
    const drafts = Object.fromEntries(many.map((q) => [q.id, 'answer']))
    expect(pendingAnswers(many, drafts, [])).toHaveLength(MAX_ANSWERS_PER_APPLY)
  })

  it('gives every question a clear status', () => {
    expect(questionStatus('q2', {}, APPLIED, OUTCOMES)).toBe('unanswered')
    expect(questionStatus('q2', { q2: 'by May' }, APPLIED, OUTCOMES)).toBe('draft')
    expect(questionStatus('q1', {}, APPLIED, OUTCOMES)).toBe('resolved')
    expect(questionStatus('q1', { q1: 'Changed my mind: ₹70,000' }, APPLIED, OUTCOMES)).toBe('draft')
    const open = { a1: { ...OUTCOMES.a1, status: 'needs_clarification' } }
    expect(questionStatus('q1', {}, APPLIED, open)).toBe('needs_clarification')
  })
})

describe('the original request is never changed', () => {
  it('is sent exactly as analysed, with answers in their own field', () => {
    const pending = pendingAnswers(BASE.questions, { q2: 'By 15 March 2027.' }, APPLIED)
    const body = buildClarifyBody(REQUEST, BASE, APPLIED, pending)
    expect(body.request).toBe(REQUEST) // spacing and line breaks included
    expect(body.request).not.toContain('15 March')
    expect(body.analysis.requirements).toBe(BASE.requirements) // the base, not an updated analysis
    expect(body.analysis.source).toBeUndefined()
    expect(body.applied[0].answer).toBe('Our total budget is ₹60,000.')
    expect(body.pending[0].answer).toBe('By 15 March 2027.')
  })

  it('copies the request unchanged and lists answers separately', () => {
    const text = formatFullResult({ request: REQUEST, analysis: UPDATED, brief: UPDATED.brief, checklist: [], completeness: { score: 50, readiness: { label: 'x' } }, answers: APPLIED })
    expect(text).toContain(`Original request\n${REQUEST}\n`)
    expect(text).toContain('Client answers to clarification questions')
    expect(text).toContain('A: Our total budget is ₹60,000.')
    expect(formatRequirements(UPDATED.requirements, 'confirmed')).toContain('Client answer: "Our total budget is ₹60,000"')
  })

  it('keeps request highlights exact, marking clarified wording as history', () => {
    const items = [
      ...UPDATED.requirements,
      { id: 'u1', title: 'Budget of ₹60,000', status: 'clarified', evidence: UPDATED.requirements[1].originalEvidence },
    ]
    const { spans, notFound } = buildHighlights(REQUEST, items)
    expect(notFound).toEqual([])
    const clarified = spans.find((s) => s.status === 'clarified')
    expect(REQUEST.slice(clarified.start, clarified.end)).toBe('Our budget is limited')
    expect(segmentText(REQUEST, spans).map((s) => s.text).join('')).toBe(REQUEST)
  })

  it('keeps provider details from the first analysis', () => {
    const now = currentAnalysis(BASE, { requirements: UPDATED.requirements })
    expect(now.provider).toBe('gemini')
    expect(now.requirements[1].status).toBe('confirmed')
  })
})

describe('mergeEditorState: updates keep the user’s work', () => {
  it('updates untouched sections and adds new tasks', () => {
    const merged = mergeEditorState(editorState(), UPDATED)
    expect(merged.brief.find((f) => f.id === 'budget').value).toMatch(/₹60,000/)
    expect(merged.checklist.map((t) => t.id)).toEqual(['d1', 'd-u1'])
    expect(merged.questions.map((q) => q.id)).toEqual(['q2'])
  })

  it('keeps an edited brief section and flags that the generated text changed', () => {
    const prev = editorState()
    prev.brief[1] = { ...prev.brief[1], value: 'About ₹55k, my own note' }
    const merged = mergeEditorState(prev, UPDATED)
    const budget = merged.brief.find((f) => f.id === 'budget')
    expect(budget.value).toBe('About ₹55k, my own note')
    expect(budget.staleEdit).toBe(true)
    expect(budget.original).toMatch(/₹60,000/) // "Use updated text" / Revert gives the new text
  })

  it('keeps ticks and edits on tasks, and flags tasks that lost their requirement instead of dropping them', () => {
    const prev = mergeEditorState(editorState(), UPDATED)
    prev.checklist = prev.checklist.map((t) => (t.id === 'd-u1' ? { ...t, done: true } : t))
    prev.checklist.push({ id: 'user-1', text: 'Call the printer', done: true, origin: 'user', originalText: 'Call the printer' })
    // The answer is revised to something vague: the budget is open again and its task is no longer generated.
    const merged = mergeEditorState(prev, BASE)
    const task = merged.checklist.find((t) => t.id === 'd-u1')
    expect(task.done).toBe(true)
    expect(task.outOfScope).toBe(true)
    expect(merged.checklist.find((t) => t.id === 'user-1')).toBeTruthy()
    // An untouched task that loses its requirement simply goes.
    const untouched = mergeEditorState(mergeEditorState(editorState(), UPDATED), BASE)
    expect(untouched.checklist.map((t) => t.id)).toEqual(['d1'])
  })

  it('flags a ticked task whose requirement changed', () => {
    const prev = mergeEditorState(editorState(), UPDATED)
    prev.checklist = prev.checklist.map((t) => (t.id === 'd-u1' ? { ...t, done: true } : t))
    const revised = { ...UPDATED, checklist: [UPDATED.checklist[0], { ...UPDATED.checklist[1], text: 'Plan and price the work within the agreed budget: Budget of ₹75,000' }] }
    const task = mergeEditorState(prev, revised).checklist.find((t) => t.id === 'd-u1')
    expect(task.done).toBe(true)
    expect(task.changed).toBe(true)
    expect(task.text).toMatch(/₹75,000/)
  })

  it('keeps edited and added questions, and never brings back a deleted one', () => {
    const prev = editorState()
    prev.questions[1] = { ...prev.questions[1], question: 'What is your exact launch date?', priority: 'low' }
    prev.questions.push({ id: 'user-q1', question: 'Do you need Tamil?', priority: 'medium', relatedIds: [], origin: 'user', originalQuestion: 'Do you need Tamil?', originalPriority: 'medium' })
    const merged = mergeEditorState(prev, UPDATED)
    expect(merged.questions.find((q) => q.id === 'q2')).toMatchObject({ question: 'What is your exact launch date?', priority: 'low' })
    expect(merged.questions.find((q) => q.id === 'user-q1')).toBeTruthy()
    const deleted = { ...editorState(), questions: [editorState().questions[0]], deletedQuestions: ['q2'] }
    expect(mergeEditorState(deleted, BASE).questions.map((q) => q.id)).toEqual(['q1'])
  })

  it('adds follow-up questions', () => {
    const withFollowUp = { ...BASE, questions: [BASE.questions[1], { id: 'q1-f', priority: 'high', question: 'Could you confirm one amount?', impact: '', relatedIds: ['u1'], followUpOf: 'q1' }] }
    const merged = mergeEditorState(editorState(), withFollowUp)
    expect(merged.questions.find((q) => q.id === 'q1-f')).toMatchObject({ origin: 'generated', followUpOf: 'q1' })
  })
})

describe('clarification progress and messages', () => {
  it('counts settled questions honestly', () => {
    expect(clarificationProgress(BASE.questions, BASE.questions, [], {})).toMatchObject({ total: 2, open: 2, percent: 0 })
    expect(clarificationProgress(BASE.questions, UPDATED.questions, APPLIED, OUTCOMES)).toMatchObject({ total: 2, resolved: 1, open: 1, percent: 50 })
    // An answer that needs further clarification is not progress: its follow-up is still open.
    const followUp = [BASE.questions[1], { id: 'q1-f', relatedIds: ['u1'], followUpOf: 'q1' }]
    const open = { a1: { status: 'needs_clarification', targets: [], followUp: {} } }
    expect(clarificationProgress(BASE.questions, followUp, APPLIED, open)).toMatchObject({ open: 2 })
  })

  it('lists questions settled by another answer', () => {
    expect(settledQuestions(BASE.questions, [], APPLIED).map((q) => q.id)).toEqual(['q2'])
  })

  it('describes what an apply did', () => {
    expect(describeOutcome(APPLIED, OUTCOMES)).toBe('Answer applied: 1 requirement confirmed.')
    const open = { a1: { status: 'needs_clarification', targets: [{ outcome: 'partial' }], followUp: { id: 'q1-f' } } }
    expect(describeOutcome(APPLIED, open)).toBe('Answer applied: 1 still needs clarification, 1 follow-up question added.')
  })
})

describe('postClarify', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('posts to /api/clarify and reports failures as retryable errors', async () => {
    const fetch = vi.fn(async () => new Response(JSON.stringify({ error: 'busy', code: 'all_providers_failed' }), { status: 503 }))
    vi.stubGlobal('fetch', fetch)
    await expect(postClarify({ request: REQUEST })).rejects.toMatchObject({ code: 'all_providers_failed', retryable: true })
    expect(fetch.mock.calls[0][0]).toBe('/api/clarify')
    expect(JSON.parse(fetch.mock.calls[0][1].body).request).toBe(REQUEST)
  })

  it('reports a cancelled request as an AbortError so stale results are ignored', async () => {
    vi.stubGlobal('fetch', vi.fn((url, { signal }) => new Promise((_, reject) => signal.addEventListener('abort', () => reject(new DOMException('x', 'AbortError'))))))
    const controller = new AbortController()
    const pending = postClarify({}, { signal: controller.signal })
    controller.abort()
    await expect(pending).rejects.toMatchObject({ name: 'AbortError' })
  })

  it('reports a network failure without losing anything', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => { throw new TypeError('offline') }))
    await expect(postClarify({})).rejects.toMatchObject({ code: 'network_error', retryable: true })
  })
})
