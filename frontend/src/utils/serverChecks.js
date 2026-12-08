// Plain-language list of the corrections the server made to the AI's output.
const plural = (n, word) => `${n} ${word}${n === 1 ? '' : /(s|sh|ch|x)$/.test(word) ? 'es' : 's'}`

export function describeServerChecks(v) {
  if (!v) return []
  const lines = []
  if (v.quotesRejected) lines.push(`Removed ${plural(v.quotesRejected, 'AI quote')} not found in the request.`)
  const unsupported = (v.downgradedToUnclear || 0) + (v.unsupportedDowngraded || 0)
  if (unsupported) lines.push(`Moved ${plural(unsupported, 'item')} without supporting text to Unclear.`)
  if (v.vagueDowngraded) lines.push(`Moved ${plural(v.vagueDowngraded, 'vague wish')} (for example “attractive” or “ASAP”) to Unclear.`)
  if (v.conflictDowngraded) lines.push(`Took ${plural(v.conflictDowngraded, 'contradicted item')} out of the confirmed scope.`)
  if (v.assumptionsRemoved) lines.push(`Removed ${plural(v.assumptionsRemoved, 'assumed feature')} the client never mentioned.`)
  if (v.excludedRemoved) lines.push(`Removed ${plural(v.excludedRemoved, 'gap')} the client explicitly excluded.`)
  if (v.duplicatesRemoved) lines.push(`Removed ${plural(v.duplicatesRemoved, 'duplicate')}.`)
  if (v.conflictsDropped) lines.push(`Dropped ${plural(v.conflictsDropped, 'conflict')} without two matching quotes.`)
  if (v.answeredRemoved) lines.push(`Removed ${plural(v.answeredRemoved, 'question')} about details the client already gave.`)
  if (v.mixedSplit) lines.push(`Split ${plural(v.mixedSplit, 'mixed statement')} into a confirmed part and a subjective word to clarify.`)
  if (v.coverageAdded) lines.push(`Added ${plural(v.coverageAdded, 'statement')} from the request that the AI did not list (marked for review).`)
  if (v.gapsAdded) lines.push(`Listed ${plural(v.gapsAdded, 'topic')} the request never mentions as missing, so each one gets a question.`)
  if (Array.isArray(v.consistencyIssues) && v.consistencyIssues.length) {
    lines.push(`Found ${v.consistencyIssues.length === 1 ? '1 inconsistency' : `${v.consistencyIssues.length} inconsistencies`} between sections. Check the results before sending.`)
  }
  if (v.injectionIgnored) lines.push(`Ignored ${plural(v.injectionIgnored, 'item')} based only on instructions aimed at the AI.`)
  return lines
}
