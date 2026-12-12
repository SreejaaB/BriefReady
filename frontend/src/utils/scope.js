// Scope summary from the server (Round 3, Improvement 3): what kind of project this is, the confirmed
// scope, and the decisions that are still open, with what each one affects. Built on the server from
// the checked requirements only, so nothing here is an AI suggestion presented as confirmed.

export const AFFECT_LABELS = {
  scope: 'Scope',
  effort: 'Effort',
  budget: 'Budget',
  timeline: 'Deadline',
}

/** The scope summary of an analysis, or null for older or mock results that have none. */
export function scopeOf(analysis) {
  const scope = analysis?.scope
  if (!scope || !Array.isArray(scope.unresolved) || !Array.isArray(scope.confirmed)) return null
  return scope
}

/** Unresolved decisions split into scope-critical ones (asked first) and the rest. */
export function splitDecisions(scope) {
  const decisions = scope?.unresolved ?? []
  return {
    critical: decisions.filter((d) => d.critical),
    other: decisions.filter((d) => !d.critical),
  }
}

export function describeAffects(affects = []) {
  return affects.map((a) => AFFECT_LABELS[a] || a)
}

/** Plain text for "Copy full result". */
export function formatScope(scope) {
  if (!scope) return ''
  const type = scope.projectType ?? {}
  const lines = [`Project scope (project type: ${type.label || 'Not stated'})`]
  if (type.note) lines.push(type.note)
  lines.push(`Confirmed scope (${scope.confirmed.length}), from the client's own words:`)
  if (!scope.confirmed.length) lines.push('- Nothing confirmed yet.')
  for (const c of scope.confirmed) lines.push(`- ${c.title}${c.preference ? ' (preference)' : ''}${c.source === 'client answer' ? ' (confirmed by client answer)' : ''}`)
  const { critical, other } = splitDecisions(scope)
  lines.push(`Unresolved scope-critical decisions (${critical.length}):`)
  if (!critical.length) lines.push('- None.')
  for (const d of critical) lines.push(`- ${d.title} [${describeAffects(d.affects).join(', ')}]: ${d.impact}`)
  if (other.length) {
    lines.push(`Other open decisions (${other.length}):`)
    for (const d of other) lines.push(`- ${d.title} [${describeAffects(d.affects).join(', ')}]: ${d.impact}`)
  }
  lines.push('No cost or time estimates are given: these decisions must be settled with the client first.')
  return lines.join('\n')
}
