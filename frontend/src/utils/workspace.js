// Navigation and summary logic for the results workspace. Pure functions so they
// can be unit-tested without a browser.
import { plural } from './messages.js'

export const SECTIONS = ['overview', 'requirements', 'clarify', 'brief']
export const FILTERS = ['confirmed', 'unclear', 'missing', 'conflict']

// Where a requirement or conflict lives in the workspace, so evidence links can
// switch to the right section and category before scrolling to it.
export function itemLocation(analysis, id) {
  if (analysis.conflicts.some((c) => c.id === id)) return { section: 'requirements', filter: 'conflict' }
  const req = analysis.requirements.find((r) => r.id === id)
  if (req && FILTERS.includes(req.status)) return { section: 'requirements', filter: req.status }
  return null
}

// The first category with items, so the Requirements section never opens on an empty list.
export function defaultFilter(counts) {
  return FILTERS.find((f) => counts[f] > 0) || 'confirmed'
}

// Short list of what the user should look at first, in order of importance.
// Each entry says where to go. Only counts real items; nothing is invented.
export function attentionItems({ counts, questions, flagged = 0, unverified = 0 }) {
  const items = []
  if (counts.conflict) items.push({ key: 'conflict', tone: 'conflict', text: `${plural(counts.conflict, 'conflict')} to resolve with your client`, target: { section: 'requirements', filter: 'conflict' } })
  const high = questions.filter((q) => q.priority === 'high').length
  if (high) items.push({ key: 'high', tone: 'question', text: `${plural(high, 'high-priority question')} to ask`, target: { section: 'clarify' } })
  if (counts.unclear) items.push({ key: 'unclear', tone: 'unclear', text: `${plural(counts.unclear, 'unclear requirement')} to clarify`, target: { section: 'requirements', filter: 'unclear' } })
  if (counts.missing) items.push({ key: 'missing', tone: 'missing', text: `${plural(counts.missing, 'missing detail')} to request`, target: { section: 'requirements', filter: 'missing' } })
  if (flagged) items.push({ key: 'flagged', tone: 'unclear', text: `${plural(flagged, 'item')} flagged for your review`, target: { section: 'requirements', filter: 'unclear' } })
  if (unverified) items.push({ key: 'unverified', tone: 'conflict', text: `${plural(unverified, 'quote')} not found in your request`, target: { section: 'requirements', filter: 'confirmed' } })
  return items
}
