import { useCallback, useEffect, useMemo, useState } from 'react'
import { CircleCheck, RotateCcw } from 'lucide-react'
import Button from '../common/Button.jsx'
import CopyButton from '../common/CopyButton.jsx'
import ConfirmDialog from '../common/ConfirmDialog.jsx'
import Tooltip from '../common/Tooltip.jsx'
import { HumanReviewNotice, MockDataNotice } from '../common/Notices.jsx'
import OriginalRequestPanel from './OriginalRequestPanel.jsx'
import OverviewSection from './OverviewSection.jsx'
import RequirementsSection from './RequirementsSection.jsx'
import QuestionsPanel from './QuestionsPanel.jsx'
import ProjectBrief from './ProjectBrief.jsx'
import DeliverablesChecklist from './DeliverablesChecklist.jsx'
import ProviderInfo from './ProviderInfo.jsx'
import WorkspaceTabs from './WorkspaceTabs.jsx'
import { useResultEditor } from '../../hooks/useResultEditor.js'
import { useClarification } from '../../hooks/useClarification.js'
import { clarificationProgress, settledQuestions } from '../../utils/clarification.js'
import { useMediaQuery } from '../../hooks/useMediaQuery.js'
import { buildHighlights, verifiedQuoteKeys } from '../../utils/evidence.js'
import { computeCompleteness } from '../../utils/completeness.js'
import { formatFullResult } from '../../utils/formatResult.js'
import { STATUS_ORDER } from '../../utils/constants.js'
import { attentionItems, defaultFilter, itemLocation } from '../../utils/workspace.js'
import { analysisSummary } from '../../utils/messages.js'
import { scopeOf } from '../../utils/scope.js'

const scrollBehavior = () => (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth')

export default function ResultsView({ request, analysis: base, onReset, onEditsChange }) {
  const editor = useResultEditor(base)
  // Client answers and the analysis they produce. The request and the base analysis never change.
  const clar = useClarification({ request, base, onAnalysisChange: editor.sync })
  const analysis = clar.analysis
  const [activeId, setActiveId] = useState(null)
  const [confirmOpen, setConfirmOpen] = useState(false)
  const [section, setSection] = useState('overview')
  const [briefTab, setBriefTab] = useState('brief')
  const [requestOpen, setRequestOpen] = useState(false)
  const [focusTarget, setFocusTarget] = useState(null) // { kind: 'card' | 'mark' | 'section', id, n }
  const isDesktop = useMediaQuery('(min-width: 1024px)')

  const evidenceItems = useMemo(
    () => [...analysis.requirements, ...analysis.conflicts.map((c) => ({ ...c, status: 'conflict' }))],
    [analysis],
  )
  // Request wording that a client answer has since clarified or superseded stays highlighted as history.
  const highlightItems = useMemo(
    () => [
      ...evidenceItems,
      ...analysis.requirements
        .filter((r) => r.originalEvidence?.length)
        .map((r) => ({ id: r.id, title: r.title, status: 'clarified', evidence: r.originalEvidence })),
    ],
    [analysis, evidenceItems],
  )
  const { spans, notFound } = useMemo(() => buildHighlights(request, highlightItems), [request, highlightItems])
  const verifiedKeys = useMemo(() => verifiedQuoteKeys(spans), [spans])
  const totalQuotes = spans.length + notFound.length
  const itemTitles = useMemo(() => Object.fromEntries(evidenceItems.map((i) => [i.id, i.title])), [evidenceItems])
  const completeness = useMemo(() => computeCompleteness(analysis.completeness), [analysis])
  const counts = useMemo(() => {
    const c = { conflict: analysis.conflicts.length }
    for (const s of STATUS_ORDER) c[s] = analysis.requirements.filter((r) => r.status === s).length
    return c
  }, [analysis])
  const [filter, setFilter] = useState(() => defaultFilter(counts))
  const attention = attentionItems({
    counts,
    questions: editor.questions,
    flagged: analysis.requirements.filter((r) => r.review).length,
    unverified: notFound.length,
  })

  const hasWork = editor.hasEdits || clar.hasAnswers
  useEffect(() => onEditsChange?.(hasWork), [hasWork, onEditsChange])
  const progress = useMemo(
    () => clarificationProgress(base.questions, analysis.questions, clar.applied, clar.outcomes),
    [base, analysis, clar.applied, clar.outcomes],
  )
  const settled = useMemo(() => settledQuestions(base.questions, analysis.questions, clar.applied), [base, analysis, clar.applied])

  // Scroll and focus after React has rendered the newly selected section.
  useEffect(() => {
    if (!focusTarget) return
    const frame = requestAnimationFrame(() => {
      const behavior = scrollBehavior()
      if (focusTarget.kind === 'card') {
        const card = document.getElementById(`item-${focusTarget.id}`)
        card?.scrollIntoView({ behavior, block: 'center' })
        card?.focus({ preventScroll: true })
      } else if (focusTarget.kind === 'mark') {
        const mark = document.querySelector(`mark[data-item~="${focusTarget.id}"]`)
        if (mark) {
          mark.scrollIntoView({ behavior, block: 'center' })
          mark.focus({ preventScroll: true })
        }
      } else if (focusTarget.kind === 'question') {
        const el = document.getElementById(`question-${focusTarget.id}`)
        el?.scrollIntoView({ behavior, block: 'center' })
        el?.focus({ preventScroll: true })
      } else if (focusTarget.kind === 'answer') {
        const el = document.getElementById(`answered-${focusTarget.id}`)
        el?.scrollIntoView({ behavior, block: 'center' })
        el?.focus({ preventScroll: true })
      } else if (focusTarget.kind === 'section') {
        document.getElementById('workspace-top')?.scrollIntoView({ behavior, block: 'start' })
        document.getElementById(`panel-${focusTarget.id}`)?.focus({ preventScroll: true })
      }
    })
    return () => cancelAnimationFrame(frame)
  }, [focusTarget])

  const navigate = useCallback((target) => {
    setSection(target.section)
    if (target.filter) setFilter(target.filter)
    setFocusTarget({ kind: 'section', id: target.section, n: Date.now() })
  }, [])

  // Evidence navigation in both directions, across sections and categories.
  const select = useCallback(
    (id, from) => {
      setActiveId(id)
      if (from === 'card') {
        setRequestOpen(true)
        setFocusTarget({ kind: 'mark', id, n: Date.now() })
        return
      }
      const loc = itemLocation(analysis, id)
      if (loc) {
        setSection(loc.section)
        setFilter(loc.filter)
      }
      setFocusTarget({ kind: 'card', id, n: Date.now() })
    },
    [analysis],
  )

  const showAnswer = useCallback((questionId) => {
    setSection('clarify')
    setFocusTarget({ kind: 'answer', id: questionId, n: Date.now() })
  }, [])

  const showQuestion = useCallback((questionId) => {
    setSection('clarify')
    setFocusTarget({ kind: 'question', id: questionId, n: Date.now() })
  }, [])

  function handleNewRequest() {
    if (hasWork || clar.busy) setConfirmOpen(true)
    else onReset()
  }

  const fullText = () =>
    formatFullResult({ request, analysis, brief: editor.brief, checklist: editor.checklist, questions: editor.questions, completeness, answers: clar.applied })

  const badges = {
    requirements: counts.confirmed + counts.unclear + counts.missing + counts.conflict,
    clarify: editor.questions.length,
    brief: `${editor.checklist.filter((i) => i.done).length}/${editor.checklist.length}`,
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-3 pt-6 sm:flex-row sm:items-end sm:justify-between">
        <div className="min-w-0">
          <p className="flex items-center gap-1.5 text-sm font-medium text-teal-800">
            <CircleCheck className="size-4" aria-hidden="true" />
            Analysis complete
            {clar.applied.length > 0 && (
              <span className="text-slate-600" data-testid="clarified-note">
                · updated with {clar.applied.length} client answer{clar.applied.length === 1 ? '' : 's'}
              </span>
            )}
          </p>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-navy-950 sm:text-3xl">{analysis.projectTitle}</h1>
        </div>
        <div className="flex flex-wrap gap-2">
          <Tooltip text="Copy the complete analysis, including your latest edits" align="end">
            {(tipId) => <CopyButton getText={fullText} label="Copy full result" size="md" describedBy={tipId} />}
          </Tooltip>
          <Tooltip text="Start analysing another client request" align="end">
            {(tipId) => (
              <Button variant="primary" icon={RotateCcw} onClick={handleNewRequest} aria-describedby={tipId}>
                New request
              </Button>
            )}
          </Tooltip>
        </div>
      </div>

      <div className="space-y-2">
        {analysis.source === 'mock' && <MockDataNotice />}
        <HumanReviewNotice />
      </div>

      <div id="workspace-top" className="scroll-mt-2" />
      <WorkspaceTabs active={section} onChange={(s) => navigate({ section: s })} badges={badges} />

      <div className="grid grid-cols-1 items-start gap-5 lg:grid-cols-[minmax(0,5fr)_minmax(0,8fr)]">
        <aside className="lg:sticky lg:top-20" aria-label="Original request">
          <OriginalRequestPanel
            text={request}
            spans={spans}
            notFound={notFound}
            totalQuotes={totalQuotes}
            injectionDetected={analysis.validation?.injectionDetected}
            activeId={activeId}
            itemTitles={itemTitles}
            onSelect={select}
            collapsible={!isDesktop}
            open={requestOpen}
            onToggle={() => setRequestOpen((o) => !o)}
          />
        </aside>

        <div className="min-w-0">
          <div id="panel-overview" role="tabpanel" aria-labelledby="tab-overview" tabIndex={-1} hidden={section !== 'overview'} className="focus:outline-none">
            <OverviewSection
              summaryText={analysisSummary(counts)}
              counts={counts}
              completeness={completeness}
              categories={analysis.completeness}
              attention={attention}
              validation={analysis.validation}
              onNavigate={navigate}
              scope={scopeOf(analysis)}
              onShowQuestion={showQuestion}
            />
          </div>
          <div id="panel-requirements" role="tabpanel" aria-labelledby="tab-requirements" tabIndex={-1} hidden={section !== 'requirements'} className="focus:outline-none">
            <RequirementsSection
              requirements={analysis.requirements}
              conflicts={analysis.conflicts}
              counts={counts}
              filter={filter}
              onFilter={setFilter}
              verifiedKeys={verifiedKeys}
              activeId={activeId}
              onSelect={select}
              onShowAnswer={showAnswer}
            />
          </div>
          <div id="panel-clarify" role="tabpanel" aria-labelledby="tab-clarify" tabIndex={-1} hidden={section !== 'clarify'} className="focus:outline-none">
            <QuestionsPanel
              questions={editor.questions}
              itemTitles={itemTitles}
              onSelect={select}
              onEdit={editor.editQuestion}
              onRevert={editor.revertQuestion}
              onAdd={editor.addQuestion}
              onRemove={editor.removeQuestion}
              clar={clar}
              progress={progress}
              settled={settled}
            />
          </div>
          <div id="panel-brief" role="tabpanel" aria-labelledby="tab-brief" tabIndex={-1} hidden={section !== 'brief'} className="space-y-4 focus:outline-none">
            <div role="group" aria-label="Brief views" className="inline-flex rounded-xl bg-slate-200/60 p-1">
              {[
                ['brief', 'Project brief'],
                ['checklist', `Checklist (${badges.brief})`],
              ].map(([key, label]) => (
                <button
                  key={key}
                  type="button"
                  aria-pressed={briefTab === key}
                  onClick={() => setBriefTab(key)}
                  className="min-h-9 rounded-lg px-4 text-sm font-medium text-slate-600 transition-colors hover:text-navy-900 focus-visible:outline-2 focus-visible:outline-teal-600 aria-pressed:bg-white aria-pressed:text-navy-950 aria-pressed:shadow-card"
                >
                  {label}
                </button>
              ))}
            </div>
            <div hidden={briefTab !== 'brief'}>
              <ProjectBrief fields={editor.brief} title={analysis.projectTitle} analysis={analysis} onChange={editor.updateBriefField} onRevert={editor.revertBriefField} onTakeUpdate={editor.takeUpdatedBrief} onKeepEdit={editor.keepBriefEdit} />
            </div>
            <div hidden={briefTab !== 'checklist'}>
              <DeliverablesChecklist items={editor.checklist} onToggle={editor.toggleItem} onEdit={editor.editItem} onAdd={editor.addItem} onRemove={editor.removeItem} onAcknowledge={editor.acknowledgeTask} />
            </div>
          </div>

          <details className="mt-6 text-xs text-slate-600" data-testid="analysis-details">
            <summary className="cursor-pointer rounded hover:text-navy-800 focus-visible:outline-2 focus-visible:outline-teal-600">Analysis details (for developers)</summary>
            <div className="mt-2">
              <ProviderInfo analysis={analysis} />
            </div>
          </details>
        </div>
      </div>

      <ConfirmDialog
        open={confirmOpen}
        title="Discard your edits?"
        message={`Starting a new request removes this analysis, ${clar.applied.length || Object.keys(clar.drafts).length ? 'the client answers you entered, ' : ''}and every change you made to the brief, questions and checklist.${clar.busy ? ' The answer being checked is cancelled.' : ''} Copy anything you need first.`}
        confirmLabel="Discard and start new"
        cancelLabel="Keep editing"
        onCancel={() => setConfirmOpen(false)}
        onConfirm={() => {
          setConfirmOpen(false)
          onReset()
        }}
      />
    </div>
  )
}
