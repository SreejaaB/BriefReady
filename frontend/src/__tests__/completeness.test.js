import { describe, expect, it } from 'vitest'
import { computeCompleteness } from '../utils/completeness.js'

describe('computeCompleteness', () => {
  it('scores covered 1, partial 0.5, missing and conflict 0', () => {
    const r = computeCompleteness([
      { status: 'covered' },
      { status: 'partial' },
      { status: 'missing' },
      { status: 'conflict' },
    ])
    expect(r.points).toBe(1.5)
    expect(r.score).toBe(38)
    expect(r.readiness.level).toBe('not-ready')
  })
  it('is never "ready" while a conflict remains', () => {
    const cats = Array.from({ length: 9 }, () => ({ status: 'covered' }))
    expect(computeCompleteness([...cats, { status: 'covered' }]).readiness.level).toBe('ready')
    expect(computeCompleteness([...cats, { status: 'conflict' }]).readiness.level).toBe('partial')
  })
  it('leaves categories that are not relevant out of the score', () => {
    const r = computeCompleteness([
      { status: 'covered' },
      { status: 'partial' },
      { status: 'not_applicable' },
      { status: 'not_applicable' },
    ])
    expect(r.total).toBe(2)
    expect(r.points).toBe(1.5)
    expect(r.score).toBe(75)
    expect(r.counts.not_applicable).toBe(2)
  })
  it('never calls a request ready for development', () => {
    const r = computeCompleteness(Array.from({ length: 10 }, () => ({ status: 'covered' })))
    expect(r.readiness.label).toBe('Mostly complete')
    expect(r.readiness.description).toMatch(/not a guarantee/)
  })
})
