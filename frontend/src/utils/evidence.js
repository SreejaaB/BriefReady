// Locates evidence quotes inside the original request.
// Matching is exact (case and punctuation included), the same rule the
// backend's Python validation will apply, so an invented quote is never highlighted.

export function findQuote(text, quote) {
  if (!text || !quote) return null
  const start = text.indexOf(quote)
  return start === -1 ? null : { start, end: start + quote.length }
}

// Status priority when highlights overlap: the most important one wins.
const STATUS_RANK = { conflict: 0, unclear: 1, confirmed: 2, clarified: 3 }

/**
 * Build highlight spans for every evidence quote.
 * @param {string} text original request
 * @param {Array<{id:string,status:string,evidence:string[]}>} items
 * @returns {{spans: Array, notFound: Array<{itemId:string, quote:string}>}}
 */
export function buildHighlights(text, items) {
  const spans = []
  const notFound = []
  for (const item of items) {
    for (const quote of item.evidence ?? []) {
      const found = findQuote(text, quote)
      if (found) spans.push({ ...found, itemId: item.id, status: item.status, quote })
      else notFound.push({ itemId: item.id, quote })
    }
  }
  return { spans, notFound }
}

/**
 * Split text into segments; each segment lists the spans that cover it.
 * Handles overlapping and nested quotes.
 */
export function segmentText(text, spans) {
  const points = new Set([0, text.length])
  for (const s of spans) {
    points.add(s.start)
    points.add(s.end)
  }
  const sorted = [...points].sort((a, b) => a - b)
  const segments = []
  for (let i = 0; i < sorted.length - 1; i++) {
    const start = sorted[i]
    const end = sorted[i + 1]
    if (start === end) continue
    const covering = spans
      .filter((s) => s.start <= start && s.end >= end)
      .sort((a, b) => STATUS_RANK[a.status] - STATUS_RANK[b.status])
    segments.push({ start, end, text: text.slice(start, end), spans: covering })
  }
  return segments
}

/** Returns a Set of quotes (per item) that were found, for "verified" labels. */
export function verifiedQuoteKeys(spans) {
  return new Set(spans.map((s) => `${s.itemId}::${s.quote}`))
}
