import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { postClarify } from '../services/api.js'
import { describeError } from '../services/analysisService.js'
import { buildClarifyBody, currentAnalysis, describeOutcome, pendingAnswers } from '../utils/clarification.js'

// Holds the client's answers for one analysis and the analysis they produce.
//
// - The original request and the base analysis (from /api/analyze) are never modified.
// - Drafts live here, not inside the question cards, so switching tabs or going Home keeps them.
// - Only one update runs at a time; buttons are disabled meanwhile, so an answer cannot be
//   submitted twice. A response that arrives after a newer action or after the analysis was
//   closed is ignored (stale), and closing the analysis cancels the request.
// - A failed update changes nothing: the analysis stays as it was and every typed answer is kept.
export function useClarification({ request, base, onAnalysisChange }) {
  const [analysis, setAnalysis] = useState(base)
  const [applied, setApplied] = useState([])
  const [outcomes, setOutcomes] = useState({})
  const [drafts, setDrafts] = useState({})
  const [busy, setBusy] = useState(null) // { questionIds, kind: 'apply' | 'remove' }
  const [error, setError] = useState(null) // { message, questionIds, retry }
  const [notice, setNotice] = useState(null) // { text, n }
  const seq = useRef(0)
  const controller = useRef(null)

  useEffect(() => () => {
    seq.current += 1
    controller.current?.abort()
  }, [])

  const setDraft = useCallback((questionId, text) => {
    setDrafts((d) => ({ ...d, [questionId]: text }))
  }, [])

  const run = useCallback(
    async (nextApplied, pending, info) => {
      const id = ++seq.current
      controller.current?.abort()
      controller.current = new AbortController()
      setBusy(info)
      setError(null)
      try {
        const res = await postClarify(buildClarifyBody(request, base, nextApplied, pending), { signal: controller.current.signal })
        if (id !== seq.current) return null
        if (!res || !res.analysis || !Array.isArray(res.applied)) throw new Error('The server returned an unexpected answer. Please try again.')
        const next = currentAnalysis(base, res.analysis)
        setAnalysis(next)
        setApplied(res.applied)
        setOutcomes(res.outcomes || {})
        onAnalysisChange?.(next)
        return res
      } catch (err) {
        if (id !== seq.current || err?.name === 'AbortError') return null
        setError({ message: describeError(err), questionIds: info.questionIds, kind: info.kind, retryable: err?.retryable !== false })
        return null
      } finally {
        if (id === seq.current) setBusy(null)
      }
    },
    [request, base, onAnalysisChange],
  )

  // Apply the typed answers of the given questions (one, or several pending ones).
  const apply = useCallback(
    async (questions, questionIds) => {
      if (busy) return
      const pending = pendingAnswers(questions, drafts, applied, questionIds)
      if (!pending.length) return
      const ids = pending.map((p) => p.questionId)
      const res = await run(applied, pending, { questionIds: ids, kind: 'apply' })
      if (!res) return
      const appliedNow = res.applied.filter((a) => ids.includes(a.questionId))
      setDrafts((d) => {
        const next = { ...d }
        for (const qid of ids) delete next[qid] // the applied answer is shown instead of the draft
        return next
      })
      setNotice({ text: describeOutcome(appliedNow, res.outcomes || {}), n: Date.now() })
    },
    [busy, drafts, applied, run],
  )

  // Remove an applied answer (its question was deleted, or the user withdrew it). No AI call is needed.
  const removeAnswer = useCallback(
    async (questionId) => {
      if (busy) return false
      const nextApplied = applied.filter((a) => a.questionId !== questionId)
      if (nextApplied.length === applied.length) return true
      const res = await run(nextApplied, [], { questionIds: [questionId], kind: 'remove' })
      if (res) setNotice({ text: 'Answer removed. Everything it confirmed is open again.', n: Date.now() })
      return Boolean(res)
    },
    [busy, applied, run],
  )

  const editAnswer = useCallback(
    (questionId) => {
      const entry = applied.find((a) => a.questionId === questionId)
      if (entry) setDrafts((d) => ({ ...d, [questionId]: d[questionId] ?? entry.answer }))
    },
    [applied],
  )

  const cancelEdit = useCallback((questionId) => {
    setDrafts((d) => {
      const next = { ...d }
      delete next[questionId]
      return next
    })
  }, [])

  const dismissError = useCallback(() => setError(null), [])

  const hasAnswers = useMemo(() => applied.length > 0 || Object.values(drafts).some((t) => t && t.trim()), [applied, drafts])

  return { analysis, applied, outcomes, drafts, busy, error, notice, hasAnswers, setDraft, apply, removeAnswer, editAnswer, cancelEdit, dismissError }
}
