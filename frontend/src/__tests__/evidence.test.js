import { describe, expect, it } from 'vitest'
import { buildHighlights, findQuote, segmentText } from '../utils/evidence.js'

describe('findQuote', () => {
  it('finds an exact quote', () => {
    expect(findQuote('Complete it ASAP.', 'ASAP')).toEqual({ start: 12, end: 16 })
  })
  it('is case sensitive and does not invent matches', () => {
    expect(findQuote('Complete it ASAP.', 'asap')).toBeNull()
    expect(findQuote('Complete it ASAP.', 'within 7 days')).toBeNull()
  })
})

describe('buildHighlights', () => {
  it('separates found and not-found quotes', () => {
    const { spans, notFound } = buildHighlights('a modern site', [
      { id: 'u1', status: 'unclear', evidence: ['modern', 'cheap'] },
    ])
    expect(spans).toHaveLength(1)
    expect(notFound).toEqual([{ itemId: 'u1', quote: 'cheap' }])
  })
})

describe('segmentText', () => {
  it('rebuilds the original text exactly', () => {
    const text = 'I need a modern website ASAP'
    const { spans } = buildHighlights(text, [
      { id: 'a', status: 'confirmed', evidence: ['modern website'] },
      { id: 'b', status: 'unclear', evidence: ['modern'] },
    ])
    const segments = segmentText(text, spans)
    expect(segments.map((s) => s.text).join('')).toBe(text)
    const modern = segments.find((s) => s.text === 'modern')
    expect(modern.spans[0].status).toBe('unclear') // higher-priority status wins on overlap
    expect(modern.spans.map((s) => s.itemId).sort()).toEqual(['a', 'b'])
  })
})
