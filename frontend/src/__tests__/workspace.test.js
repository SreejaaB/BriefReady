import { describe, expect, it } from 'vitest'
import { attentionItems, defaultFilter, itemLocation } from '../utils/workspace.js'
import { completenessSummary, loadingMessage } from '../utils/messages.js'
import { describeError, errorTitle } from '../services/analysisService.js'
import { MOCK_ANALYSIS } from '../data/mockAnalysis.js'

describe('itemLocation (cross-section evidence navigation)', () => {
  it('sends each requirement to its own category tab', () => {
    for (const r of MOCK_ANALYSIS.requirements) {
      expect(itemLocation(MOCK_ANALYSIS, r.id)).toEqual({ section: 'requirements', filter: r.status })
    }
  })
  it('sends conflicts to the Conflicts tab', () => {
    for (const c of MOCK_ANALYSIS.conflicts) expect(itemLocation(MOCK_ANALYSIS, c.id)).toEqual({ section: 'requirements', filter: 'conflict' })
  })
  it('returns null for unknown ids', () => {
    expect(itemLocation(MOCK_ANALYSIS, 'nope')).toBeNull()
  })
})

describe('defaultFilter', () => {
  it('opens the first non-empty category', () => {
    expect(defaultFilter({ confirmed: 0, unclear: 2, missing: 1, conflict: 0 })).toBe('unclear')
    expect(defaultFilter({ confirmed: 0, unclear: 0, missing: 0, conflict: 0 })).toBe('confirmed')
  })
})

describe('attentionItems', () => {
  it('lists conflicts first and links each entry to a section', () => {
    const items = attentionItems({
      counts: { confirmed: 3, unclear: 1, missing: 2, conflict: 1 },
      questions: [{ priority: 'high' }, { priority: 'high' }, { priority: 'low' }],
    })
    expect(items.map((i) => i.text)).toEqual([
      '1 conflict to resolve with your client',
      '2 high-priority questions to ask',
      '1 unclear requirement to clarify',
      '2 missing details to request',
    ])
    expect(items[0].target).toEqual({ section: 'requirements', filter: 'conflict' })
    expect(items[1].target).toEqual({ section: 'clarify' })
  })
  it('is empty when nothing needs attention', () => {
    expect(attentionItems({ counts: { confirmed: 5, unclear: 0, missing: 0, conflict: 0 }, questions: [] })).toEqual([])
  })
  it('reports flagged items and unverified quotes', () => {
    const items = attentionItems({ counts: { confirmed: 1, unclear: 0, missing: 0, conflict: 0 }, questions: [], flagged: 1, unverified: 2 })
    expect(items.map((i) => i.key)).toEqual(['flagged', 'unverified'])
  })
})

describe('user-facing messages', () => {
  it('loading messages depend only on elapsed time and never show a percentage', () => {
    expect(loadingMessage(0).title).toBe('Analysing your client request…')
    expect(loadingMessage(8).title).toMatch(/Looking for requirements/)
    expect(loadingMessage(25).title).toMatch(/taking a little longer/)
    for (const s of [0, 8, 25]) expect(JSON.stringify(loadingMessage(s))).not.toMatch(/%/)
  })
  it('completeness summary never promises readiness and mentions conflicts first', () => {
    expect(completenessSummary(95, 1)).toMatch(/conflicting/)
    expect(completenessSummary(95, 0)).toMatch(/Review the open points/)
    expect(completenessSummary(40, 0)).toMatch(/Clarify them/)
  })
  it('gives each error type a plain heading', () => {
    expect(errorTitle('network_error')).toBe('Can’t reach BriefReady')
    expect(errorTitle('rate_limited')).toBe('Usage limit reached')
    expect(errorTitle('all_providers_failed')).toBe('The AI service is busy')
    expect(errorTitle('something_else')).toBe('The request could not be analysed')
  })
  it('network errors no longer mention the backend in the main message', () => {
    expect(describeError({ code: 'network_error' })).not.toMatch(/backend/i)
  })
})

describe('analysisSummary', () => {
  it('is built from the real counts', async () => {
    const { analysisSummary } = await import('../utils/messages.js')
    expect(analysisSummary({ confirmed: 1, unclear: 2, missing: 0, conflict: 1 })).toBe(
      'BriefReady found 1 confirmed requirement, 2 unclear, 0 missing and 1 conflict in this request.',
    )
  })
})
