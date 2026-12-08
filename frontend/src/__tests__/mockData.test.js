import { describe, expect, it } from 'vitest'
import { MOCK_ANALYSIS } from '../data/mockAnalysis.js'
import { SAMPLE_REQUEST } from '../data/sampleRequest.js'
import { formatFullResult } from '../utils/formatResult.js'
import { computeCompleteness } from '../utils/completeness.js'

describe('mock analysis data', () => {
  it('is labelled as mock', () => {
    expect(MOCK_ANALYSIS.source).toBe('mock')
  })
  it('only uses evidence that appears word-for-word in the sample request', () => {
    const quotes = [...MOCK_ANALYSIS.requirements, ...MOCK_ANALYSIS.conflicts].flatMap((i) => i.evidence)
    for (const q of quotes) expect(SAMPLE_REQUEST, q).toContain(q)
  })
  it('has no evidence for missing requirements', () => {
    for (const r of MOCK_ANALYSIS.requirements.filter((x) => x.status === 'missing')) expect(r.evidence).toEqual([])
  })
  it('links questions and checklist items to real ids', () => {
    const ids = new Set([...MOCK_ANALYSIS.requirements, ...MOCK_ANALYSIS.conflicts].map((i) => i.id))
    for (const q of MOCK_ANALYSIS.questions) for (const id of q.relatedIds) expect(ids.has(id), id).toBe(true)
    const confirmed = new Set(MOCK_ANALYSIS.requirements.filter((r) => r.status === 'confirmed').map((r) => r.id))
    for (const c of MOCK_ANALYSIS.checklist) for (const id of c.requirementIds) expect(confirmed.has(id), id).toBe(true)
  })
})

describe('formatFullResult', () => {
  it('includes the mock disclaimer and the edited brief', () => {
    const brief = [{ id: 'x', label: 'Budget', value: '₹40,000' }]
    const text = formatFullResult({
      request: SAMPLE_REQUEST,
      analysis: MOCK_ANALYSIS,
      brief,
      checklist: [{ text: 'Task', done: true }],
      completeness: computeCompleteness(MOCK_ANALYSIS.completeness),
      questions: [{ id: 'q1', priority: 'high', question: 'Edited question?' }],
    })
    expect(text).toContain('Mock demonstration data, not AI-generated')
    expect(text).toContain('₹40,000')
    expect(text).toContain('[x] Task')
    expect(text).toContain('Edited question?')
  })
})
