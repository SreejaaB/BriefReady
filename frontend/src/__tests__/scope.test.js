import { describe, expect, it } from 'vitest'
import { describeAffects, formatScope, scopeOf, splitDecisions } from '../utils/scope.js'
import { formatFullResult } from '../utils/formatResult.js'
import { mergeEditorState } from '../utils/clarification.js'
import { MOCK_ANALYSIS } from '../data/mockAnalysis.js'

const SCOPE = {
  projectType: { types: ['branding'], label: 'Logo and branding', known: true, mixed: false, note: '' },
  confirmed: [
    { id: 'c1', title: 'Logo for Leaf & Ladle', category: 'goal', source: 'request' },
    { id: 'u2', title: 'Budget of ₹15,000', category: 'budget', source: 'client answer' },
  ],
  excluded: [],
  unresolved: [
    { id: 's-m1', title: 'Timeline', category: 'timeline', status: 'missing', itemIds: ['m1'], affects: ['timeline', 'effort'],
      critical: true, impact: 'Without a date the work cannot be scheduled.', questionId: 'q1' },
    { id: 's-m2', title: 'Completion criteria', category: 'acceptance', status: 'missing', itemIds: ['m2'], affects: ['timeline'],
      critical: false, impact: 'Without agreed completion criteria, sign-off can be delayed.', questionId: 'q2' },
  ],
  summary: { confirmed: 2, unresolved: 2, critical: 1, criticalAsked: 1 },
}

describe('scope summary', () => {
  it('is null for results without one (mock data, older results)', () => {
    expect(scopeOf(MOCK_ANALYSIS)).toBeNull()
    expect(scopeOf({ scope: { unresolved: 'x' } })).toBeNull()
    expect(scopeOf({ scope: SCOPE })).toBe(SCOPE)
  })
  it('splits scope-critical decisions from the rest', () => {
    const { critical, other } = splitDecisions(SCOPE)
    expect(critical.map((d) => d.id)).toEqual(['s-m1'])
    expect(other.map((d) => d.id)).toEqual(['s-m2'])
  })
  it('names what each decision affects in plain words', () => {
    expect(describeAffects(['scope', 'effort', 'budget', 'timeline'])).toEqual(['Scope', 'Effort', 'Budget', 'Deadline'])
  })
  it('copies confirmed and unresolved scope separately, with no estimates', () => {
    const text = formatScope(SCOPE)
    expect(text).toContain('project type: Logo and branding')
    expect(text).toContain('Budget of ₹15,000 (confirmed by client answer)')
    expect(text).toContain('Unresolved scope-critical decisions (1):')
    expect(text).toContain('- Timeline [Deadline, Effort]')
    expect(text).toContain('Other open decisions (1):')
    expect(text).toContain('No cost or time estimates are given')
  })
  it('is part of the full copied result only when present', () => {
    const base = { ...MOCK_ANALYSIS }
    const args = { request: 'req', brief: MOCK_ANALYSIS.brief, checklist: MOCK_ANALYSIS.checklist, completeness: { score: 50, readiness: { label: 'x' } } }
    expect(formatFullResult({ ...args, analysis: base })).not.toContain('Project scope')
    expect(formatFullResult({ ...args, analysis: { ...base, scope: SCOPE } })).toContain('Project scope (project type: Logo and branding)')
  })
})

describe('question priority notes survive clarification updates', () => {
  it('takes the new priority reason and blocks, and keeps an edited wording', () => {
    const q = { id: 'q1', priority: 'high', question: 'When?', impact: 'x', relatedIds: ['m1'], blocks: [], affects: ['timeline'], priorityReason: 'Old.' }
    const prev = {
      brief: [], checklist: [], deletedQuestions: [], deletedTasks: [], removedGenerated: 0,
      questions: [{ ...q, question: 'My wording', origin: 'generated', originalQuestion: 'When?', originalPriority: 'high' }],
    }
    const next = { brief: [], checklist: [], questions: [{ ...q, priorityReason: 'New reason.', blocks: ['design'] }] }
    const merged = mergeEditorState(prev, next)
    expect(merged.questions[0].question).toBe('My wording')
    expect(merged.questions[0].priorityReason).toBe('New reason.')
    expect(merged.questions[0].blocks).toEqual(['design'])
  })
})
