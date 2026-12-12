import { useCallback, useMemo, useState } from 'react'
import { mergeEditorState } from '../utils/clarification.js'

// Holds the user's editable copy of the brief, checklist and questions. The original
// generated values are kept alongside, so the UI can show what was edited and
// offer "revert", and the analysis object itself is never mutated.

let nextUserItem = 1
let nextUserQuestion = 1

function initialState(analysis) {
  return {
    brief: analysis.brief.map((f) => ({ ...f, original: f.value })),
    checklist: analysis.checklist.map((i) => ({ ...i, done: false, origin: 'generated', originalText: i.text })),
    questions: analysis.questions.map((q) => ({
      ...q,
      origin: 'generated',
      originalQuestion: q.question,
      originalPriority: q.priority,
    })),
    removedGenerated: 0,
    deletedQuestions: [],
    deletedTasks: [],
  }
}

export function useResultEditor(analysis) {
  const [state, setState] = useState(() => initialState(analysis))

  const updateBriefField = useCallback((id, value) => {
    setState((s) => ({ ...s, brief: s.brief.map((f) => (f.id === id ? { ...f, value } : f)) }))
  }, [])

  const revertBriefField = useCallback((id) => {
    setState((s) => ({ ...s, brief: s.brief.map((f) => (f.id === id ? { ...f, value: f.original, staleEdit: false } : f)) }))
  }, [])

  const toggleItem = useCallback((id) => {
    setState((s) => ({ ...s, checklist: s.checklist.map((i) => (i.id === id ? { ...i, done: !i.done } : i)) }))
  }, [])

  const editItem = useCallback((id, text) => {
    setState((s) => ({ ...s, checklist: s.checklist.map((i) => (i.id === id ? { ...i, text } : i)) }))
  }, [])

  const addItem = useCallback((text) => {
    const id = `user-${nextUserItem++}`
    setState((s) => ({ ...s, checklist: [...s.checklist, { id, text, done: false, origin: 'user', originalText: text }] }))
  }, [])

  const removeItem = useCallback((id) => {
    setState((s) => {
      const item = s.checklist.find((i) => i.id === id)
      return {
        ...s,
        checklist: s.checklist.filter((i) => i.id !== id),
        removedGenerated: s.removedGenerated + (item?.origin === 'generated' ? 1 : 0),
        deletedTasks: item?.origin === 'generated' ? [...s.deletedTasks, id] : s.deletedTasks,
      }
    })
  }, [])

  const editQuestion = useCallback((id, changes) => {
    setState((s) => ({ ...s, questions: s.questions.map((q) => (q.id === id ? { ...q, ...changes } : q)) }))
  }, [])

  const revertQuestion = useCallback((id) => {
    setState((s) => ({
      ...s,
      questions: s.questions.map((q) => (q.id === id ? { ...q, question: q.originalQuestion, priority: q.originalPriority } : q)),
    }))
  }, [])

  const addQuestion = useCallback((question, priority) => {
    const id = `user-q${nextUserQuestion++}`
    setState((s) => ({
      ...s,
      questions: [
        ...s.questions,
        { id, question, priority, impact: '', relatedIds: [], origin: 'user', originalQuestion: question, originalPriority: priority },
      ],
    }))
  }, [])

  const removeQuestion = useCallback((id) => {
    setState((s) => {
      const q = s.questions.find((x) => x.id === id)
      return {
        ...s,
        questions: s.questions.filter((x) => x.id !== id),
        removedGenerated: s.removedGenerated + (q?.origin === 'generated' ? 1 : 0),
        deletedQuestions: q?.origin === 'generated' ? [...s.deletedQuestions, id] : s.deletedQuestions,
      }
    })
  }, [])

  // A clarification answer changed the analysis: take the update, keeping the user's edits (see mergeEditorState).
  const sync = useCallback((next) => setState((s) => mergeEditorState(s, next)), [])

  const takeUpdatedBrief = useCallback((id) => {
    setState((s) => ({
      ...s,
      brief: s.brief
        .filter((f) => !(f.id === id && f.removed))
        .map((f) => (f.id === id ? { ...f, value: f.original, staleEdit: false } : f)),
    }))
  }, [])

  const keepBriefEdit = useCallback((id) => {
    setState((s) => ({ ...s, brief: s.brief.map((f) => (f.id === id ? { ...f, staleEdit: false } : f)) }))
  }, [])

  const acknowledgeTask = useCallback((id) => {
    setState((s) => ({ ...s, checklist: s.checklist.map((i) => (i.id === id ? { ...i, changed: false } : i)) }))
  }, [])

  const hasEdits = useMemo(
    () =>
      state.removedGenerated > 0 ||
      state.brief.some((f) => f.value !== f.original) ||
      state.checklist.some((i) => i.origin === 'user' || i.done || i.text !== i.originalText) ||
      state.questions.some((q) => q.origin === 'user' || q.question !== q.originalQuestion || q.priority !== q.originalPriority),
    [state],
  )

  return {
    ...state,
    hasEdits,
    updateBriefField,
    revertBriefField,
    toggleItem,
    editItem,
    addItem,
    removeItem,
    editQuestion,
    revertQuestion,
    addQuestion,
    removeQuestion,
    sync,
    takeUpdatedBrief,
    keepBriefEdit,
    acknowledgeTask,
  }
}
