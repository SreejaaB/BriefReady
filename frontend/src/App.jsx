import { useCallback, useEffect, useRef, useState } from 'react'
import { ArrowRight, History } from 'lucide-react'
import Header from './components/layout/Header.jsx'
import Footer from './components/layout/Footer.jsx'
import Intro from './components/layout/Intro.jsx'
import { AboutDialog, HowItWorksDialog } from './components/layout/InfoDialogs.jsx'
import RequestInput from './components/request/RequestInput.jsx'
import { EmptyState, ErrorState, LoadingState } from './components/request/AnalysisStates.jsx'
import ResultsView from './components/results/ResultsView.jsx'
import ConfirmDialog from './components/common/ConfirmDialog.jsx'
import { analyseRequest, describeError, validateRequest } from './services/analysisService.js'
import { SAMPLE_REQUEST } from './data/sampleRequest.js'

const focusInput = () => {
  const el = document.getElementById('request-input')
  document.getElementById('analyse')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  el?.focus({ preventScroll: true })
}

// status: idle | loading | success | error
// view: home (landing + request box) | workspace (results). Going Home keeps an
// open analysis, with all edits, so the user can return to it.
export default function App() {
  const [input, setInput] = useState('')
  const [status, setStatus] = useState('idle')
  const [view, setView] = useState('home')
  const [validationError, setValidationError] = useState(null)
  const [error, setError] = useState(null)
  // The submitted request is stored separately from the input box and from
  // the editable results, so it always shows exactly what was analysed.
  const [result, setResult] = useState(null) // { id, request, analysis }
  const [resultHasEdits, setResultHasEdits] = useState(false)
  const [lastSubmitted, setLastSubmitted] = useState('')
  const [dialog, setDialog] = useState(null) // 'how' | 'about' | 'replace' | null
  const runId = useRef(0)
  const controller = useRef(null)

  async function run(text) {
    const id = ++runId.current
    controller.current?.abort()
    controller.current = new AbortController()
    setLastSubmitted(text)
    setStatus('loading')
    setError(null)
    try {
      const analysis = await analyseRequest(text, { signal: controller.current.signal })
      if (id !== runId.current) return
      setResult({ id, request: text, analysis })
      setResultHasEdits(false)
      setStatus('success')
      setView('workspace')
      window.scrollTo({ top: 0 })
    } catch (err) {
      if (id !== runId.current || err?.name === 'AbortError') return
      // No mock fallback: a failed live analysis is always shown as an error.
      setError({
        message: describeError(err),
        code: err.code,
        status: err.status,
        retryable: err.retryable !== false,
        retryAfterSeconds: err.retryAfterSeconds,
        upstream: err.upstream,
        attempts: err.attempts,
        provider: err.provider,
        providers: err.providers,
      })
      setStatus('error')
    }
  }

  function handleAnalyse() {
    const invalid = validateRequest(input)
    setValidationError(invalid)
    if (invalid) return
    if (result && resultHasEdits) {
      setDialog('replace')
      return
    }
    run(input)
  }

  function cancel() {
    runId.current += 1
    controller.current?.abort()
    setStatus(result ? 'success' : 'idle')
  }

  function handleChange(value) {
    setInput(value)
    if (validationError) setValidationError(null)
  }

  function loadSample() {
    setInput(SAMPLE_REQUEST)
    setValidationError(null)
    if (status === 'error') setStatus(result ? 'success' : 'idle')
  }

  function clearInput() {
    setInput('')
    setValidationError(null)
    if (status === 'error') setStatus(result ? 'success' : 'idle')
    document.getElementById('request-input')?.focus()
  }

  function reset() {
    runId.current += 1
    controller.current?.abort()
    setResult(null)
    setResultHasEdits(false)
    setInput('')
    setStatus('idle')
    setError(null)
    setView('home')
    window.scrollTo({ top: 0 })
    requestAnimationFrame(() => document.getElementById('request-input')?.focus())
  }

  function goHome() {
    setDialog(null)
    setView('home')
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  function startFromHero() {
    setDialog(null)
    setView('home')
    requestAnimationFrame(focusInput)
  }

  function sampleFromHero() {
    loadSample()
    requestAnimationFrame(focusInput)
  }

  const onEditsChange = useCallback((v) => setResultHasEdits(v), [])

  // Answers and edits live only in this tab (no database). Warn before a refresh or close would lose them.
  useEffect(() => {
    if (!result || !resultHasEdits) return undefined
    const warn = (e) => {
      e.preventDefault()
      e.returnValue = ''
    }
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [result, resultHasEdits])
  const showWorkspace = view === 'workspace' && result

  return (
    <div className="flex min-h-screen flex-col bg-canvas text-slate-900">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-50 focus:rounded-md focus:bg-white focus:px-3 focus:py-2 focus:text-navy-900">
        Skip to content
      </a>
      <Header view={showWorkspace ? 'workspace' : 'home'} onHome={goHome} onHowItWorks={() => setDialog('how')} onAbout={() => setDialog('about')} />
      <main id="main" className="mx-auto w-full max-w-7xl flex-1 px-4 sm:px-6">
        {/* Kept mounted while on Home so edits survive a visit to the start page. */}
        {result && (
          <div hidden={!showWorkspace}>
            <ResultsView key={result.id} request={result.request} analysis={result.analysis} onReset={reset} onEditsChange={onEditsChange} />
          </div>
        )}
        {!showWorkspace && (
          <>
            <Intro onStart={startFromHero} onSample={sampleFromHero} />
            {result && (
              <div className="mb-4 flex flex-col gap-3 rounded-2xl border border-teal-200 bg-teal-50/60 px-4 py-3 sm:flex-row sm:items-center sm:justify-between" data-testid="open-analysis">
                <p className="flex items-center gap-2 text-sm text-navy-950">
                  <History className="size-4 shrink-0 text-teal-700" aria-hidden="true" />
                  Your analysis of <strong className="font-semibold">{result.analysis.projectTitle}</strong> is still open{resultHasEdits ? ', with your edits and answers' : ''}.
                </p>
                <button
                  type="button"
                  onClick={() => {
                    setView('workspace')
                    window.scrollTo({ top: 0 })
                  }}
                  className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-white px-3 py-2 text-sm font-medium text-teal-800 shadow-card ring-1 ring-teal-600/30 hover:bg-teal-50 focus-visible:outline-2 focus-visible:outline-teal-600"
                >
                  Return to analysis
                  <ArrowRight className="size-4" aria-hidden="true" />
                </button>
              </div>
            )}
            <div className="space-y-5">
              <RequestInput
                value={input}
                onChange={handleChange}
                onSubmit={handleAnalyse}
                onLoadSample={loadSample}
                onClear={clearInput}
                loading={status === 'loading'}
                validationError={validationError}
              />
              {status === 'loading' && <LoadingState onCancel={cancel} />}
              {status === 'error' && error && (
                <ErrorState error={error} onRetry={error.retryable ? () => run(lastSubmitted) : null} />
              )}
              {status === 'idle' && <EmptyState />}
            </div>
          </>
        )}
      </main>
      <Footer onAbout={() => setDialog('about')} />

      <HowItWorksDialog open={dialog === 'how'} onClose={() => setDialog(null)} onStart={startFromHero} />
      <AboutDialog open={dialog === 'about'} onClose={() => setDialog(null)} />
      <ConfirmDialog
        open={dialog === 'replace'}
        title="Replace your current analysis?"
        message="Analysing a new request replaces the open analysis, the client answers you entered and every change you made to its brief, questions and checklist. Copy anything you need first."
        confirmLabel="Replace and analyse"
        cancelLabel="Keep my analysis"
        onCancel={() => setDialog(null)}
        onConfirm={() => {
          setDialog(null)
          run(input)
        }}
      />
    </div>
  )
}
