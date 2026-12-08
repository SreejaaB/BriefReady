import { describe, expect, it } from 'vitest'
import { describeServerChecks } from '../utils/serverChecks.js'

describe('describeServerChecks', () => {
  it('lists each correction in plain language', () => {
    const lines = describeServerChecks({ quotesRejected: 1, vagueDowngraded: 3, assumptionsRemoved: 2, duplicatesRemoved: 0 })
    expect(lines).toEqual([
      'Removed 1 AI quote not found in the request.',
      'Moved 3 vague wishes (for example “attractive” or “ASAP”) to Unclear.',
      'Removed 2 assumed features the client never mentioned.',
    ])
  })
  it('is empty when nothing was corrected or for older responses', () => {
    expect(describeServerChecks({ quotesRejected: 0 })).toEqual([])
    expect(describeServerChecks(undefined)).toEqual([])
  })
})

describe('final quality fix: new corrections and zero questions', () => {
  it('explains removed already-answered questions and split mixed statements', async () => {
    expect(describeServerChecks({ answeredRemoved: 2, mixedSplit: 1 })).toEqual([
      'Removed 2 questions about details the client already gave.',
      'Split 1 mixed statement into a confirmed part and a subjective word to clarify.',
    ])
  })
  it('copies a clear message when no questions are needed', async () => {
    const { formatQuestions, formatRequirements } = await import('../utils/formatResult.js')
    expect(formatQuestions([])).toBe('Client clarification questions\nNo clarification questions needed.')
    const reqs = [{ id: 'c1', status: 'confirmed', title: 'Arial font', detail: 'Arial', evidence: ['Ideally Arial'], preference: true }]
    expect(formatRequirements(reqs, 'confirmed')).toMatch(/Arial font \(preference\): Arial/)
  })
})

describe('final reliability fix: coverage, gaps and consistency', () => {
  it('explains statements added by the coverage check and listed gaps', () => {
    expect(describeServerChecks({ coverageAdded: 2, gapsAdded: 1, consistencyIssues: [] })).toEqual([
      'Added 2 statements from the request that the AI did not list (marked for review).',
      'Listed 1 topic the request never mentions as missing, so each one gets a question.',
    ])
  })
  it('warns when sections disagree', () => {
    expect(describeServerChecks({ consistencyIssues: ['a', 'b'] })).toEqual([
      'Found 2 inconsistencies between sections. Check the results before sending.',
    ])
  })
  it('prints the optional preferences section with its own label', async () => {
    const { formatBrief } = await import('../utils/formatResult.js')
    const text = formatBrief([
      { id: 'design', label: 'Design', value: '• Colours: “Use green”' },
      { id: 'preferences', label: 'Preferences (optional)', value: '• Ideally recycled paper: “ideally recycled paper”' },
    ], 'Test')
    expect(text).toMatch(/Preferences \(optional\)/)
    expect(text).toMatch(/ideally recycled paper/)
  })
})
