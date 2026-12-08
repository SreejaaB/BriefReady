// Plain, honest progress messages for the loading state. They depend only on
// elapsed time: BriefReady cannot see inside the AI's processing, so no
// stages or percentages are invented.
export function loadingMessage(seconds) {
  if (seconds >= 20) {
    return {
      title: 'This is taking a little longer than usual.',
      detail: 'The AI service may be busy. BriefReady retries automatically and can switch to its backup service. You can cancel at any time.',
    }
  }
  if (seconds >= 6) {
    return { title: 'Looking for requirements and details that need clarification.', detail: 'Most requests take 10 to 30 seconds.' }
  }
  return { title: 'Analysing your client request…', detail: 'Most requests take 10 to 30 seconds.' }
}

// One-sentence summary under the completeness score. Never promises readiness.
export function completenessSummary(score, conflictCount) {
  if (conflictCount > 0) return 'Your client has given conflicting instructions. Clarify these before estimating or starting.'
  if (score >= 85) return 'Your request covers most of the important details. Review the open points before you start.'
  if (score >= 60) return 'Your request covers some important details, but several areas still need clarification.'
  return 'Many important details are unclear or missing. Clarify them with your client before starting.'
}

export function plural(n, one, many = `${one}s`) {
  return `${n} ${n === 1 ? one : many}`
}

// One-sentence summary of the analysis, built only from the real counts.
export function analysisSummary(counts) {
  const parts = [
    plural(counts.confirmed, 'confirmed requirement'),
    `${counts.unclear} unclear`,
    `${counts.missing} missing`,
    plural(counts.conflict, 'conflict'),
  ]
  return `BriefReady found ${parts.slice(0, -1).join(', ')} and ${parts.at(-1)} in this request.`
}
