import { describeProvenance } from './provenance.js'
import { formatScope, scopeOf } from './scope.js'
import { PRIORITY_META, PRIORITY_ORDER, STATUS_META, COMPLETENESS_META } from './constants.js'

// Plain-text formatters used by every copy button. They read the current,
// possibly user-edited state, so what is copied is what the user sees.

export function formatRequirements(requirements, status) {
  const items = requirements.filter((r) => r.status === status)
  const lines = [`${STATUS_META[status].plural} (${items.length})`]
  for (const r of items) {
    lines.push(`- ${r.title}${r.preference ? ' (preference)' : ''}: ${r.detail}`)
    for (const q of r.evidence ?? []) lines.push(`  Evidence: "${q}"`)
    if (r.clarification?.outcome === 'resolved') {
      for (const q of r.clarification.quotes ?? []) lines.push(`  Client answer: "${q}" (to: ${r.clarification.question})`)
      for (const q of r.originalEvidence ?? []) lines.push(`  Originally in the request: "${q}"`)
    }
    if (r.reason) lines.push(`  Why it matters: ${r.reason}`)
  }
  return lines.join('\n')
}

export function formatConflicts(conflicts) {
  const lines = [`Conflicts (${conflicts.length})`]
  for (const c of conflicts) {
    lines.push(`- ${c.title}: ${c.explanation}`)
    for (const q of c.evidence) lines.push(`  Evidence: "${q}"`)
  }
  return lines.join('\n')
}

export function formatCompleteness(categories, summary) {
  const lines = [`Requirement completeness: ${summary.score}% (${summary.readiness.label})`]
  for (const c of categories) lines.push(`- ${c.label}: ${COMPLETENESS_META[c.status]?.label ?? c.status}. ${c.note}`)
  lines.push('Score = points / relevant categories (covered 1, partly 0.5, missing or conflicting 0). Not a guarantee of readiness.')
  return lines.join('\n')
}

export function formatQuestions(questions) {
  const lines = ['Client clarification questions']
  if (!questions.length) lines.push('No clarification questions needed.')
  let n = 1
  for (const p of PRIORITY_ORDER) {
    const group = questions.filter((q) => q.priority === p)
    if (!group.length) continue
    lines.push('', PRIORITY_META[p].label)
    for (const q of group) lines.push(`${n++}. ${q.question}`)
  }
  return lines.join('\n')
}

export function formatBrief(fields, title) {
  const lines = [`Project brief${title ? `: ${title}` : ''}`]
  for (const f of fields) lines.push('', `${f.label}`, f.value.trim() || 'To be confirmed')
  return lines.join('\n')
}

export function formatChecklist(items) {
  const lines = ['Deliverables checklist']
  for (const i of items) lines.push(`[${i.done ? 'x' : ' '}] ${i.text}`)
  return lines.join('\n')
}

export function formatAnswers(answers) {
  const lines = ['Client answers to clarification questions (kept separately from the original request)']
  for (const a of answers) lines.push(`- Q: ${a.question}`, `  A: ${a.answer}`)
  return lines.join('\n')
}

export function formatFullResult({ request, analysis, brief, checklist, completeness, questions, answers = [] }) {
  const parts = [
    'BriefReady analysis',
    analysis.source === 'mock' ? 'NOTE: Mock demonstration data, not AI-generated.' : 'NOTE: AI-generated. Verify before use.',
    ...(analysis.model ? [describeProvenance(analysis)] : []),
    '',
    'Original request',
    request,
    '',
    ...(answers.length ? [formatAnswers(answers), ''] : []),
    formatRequirements(analysis.requirements, 'confirmed'),
    '',
    formatRequirements(analysis.requirements, 'unclear'),
    '',
    formatRequirements(analysis.requirements, 'missing'),
    '',
    formatConflicts(analysis.conflicts),
    '',
    formatCompleteness(analysis.completeness, completeness),
    '',
    ...(scopeOf(analysis) ? [formatScope(scopeOf(analysis)), ''] : []),
    formatQuestions(questions ?? analysis.questions),
    '',
    formatBrief(brief, analysis.projectTitle),
    '',
    formatChecklist(checklist),
  ]
  return parts.join('\n')
}
