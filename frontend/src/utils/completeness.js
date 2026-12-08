import { COMPLETENESS_META } from './constants.js'

/**
 * Deterministic completeness score, from the categories the server built from
 * the validated requirements.
 *
 * Score = points / number of RELEVANT categories, where covered = 1,
 * partial = 0.5, missing = 0, conflict = 0. Categories marked "not_applicable"
 * (for example payment when nothing is sold) are left out, so a request is not
 * penalised for topics that do not apply to it.
 *
 * The score says how many of the usual topics the request covers. It is not a
 * guarantee that the project is ready for development.
 */
export function computeCompleteness(categories) {
  const counts = { covered: 0, partial: 0, missing: 0, conflict: 0, not_applicable: 0 }
  let points = 0
  let total = 0
  for (const c of categories) {
    counts[c.status] = (counts[c.status] ?? 0) + 1
    const p = COMPLETENESS_META[c.status]?.points
    if (p === null || p === undefined) continue
    total += 1
    points += p
  }
  const score = total === 0 ? 0 : Math.round((points / total) * 100)
  return { counts, points, total, score, readiness: getReadiness(score, counts.conflict) }
}

export function getReadiness(score, conflictCount) {
  if (score >= 85 && conflictCount === 0) {
    return {
      level: 'ready',
      label: 'Mostly complete',
      description: 'Most relevant topics are covered. This is not a guarantee: review every item and the open questions first.',
    }
  }
  if (score >= 60) {
    return { level: 'partial', label: 'Partly complete', description: 'Some key decisions are still open. Clarify them before estimating.' }
  }
  return { level: 'not-ready', label: 'Needs clarification', description: 'Too much is unclear, missing or contradictory to start development.' }
}
