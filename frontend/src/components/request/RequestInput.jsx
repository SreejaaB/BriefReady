import { Eraser, FileText, LoaderCircle, Search } from 'lucide-react'
import Button from '../common/Button.jsx'
import Tooltip from '../common/Tooltip.jsx'
import { PrivacyNotice } from '../common/Notices.jsx'
import { MAX_REQUEST_CHARS } from '../../utils/constants.js'

export default function RequestInput({ value, onChange, onSubmit, onLoadSample, onClear, loading, validationError }) {
  const length = value.length
  const overLimit = length > MAX_REQUEST_CHARS
  const nearLimit = !overLimit && length > MAX_REQUEST_CHARS * 0.9

  function handleSubmit(e) {
    e.preventDefault()
    onSubmit()
  }

  return (
    <section id="analyse" aria-labelledby="request-heading" className="scroll-mt-6 rounded-2xl border border-slate-200/80 bg-white shadow-raised">
      <form onSubmit={handleSubmit} noValidate>
        <div className="px-5 pt-5 sm:px-6 sm:pt-6">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h2 id="request-heading" className="text-lg font-semibold text-navy-950">
                <label htmlFor="request-input">Paste your client’s request</label>
              </h2>
              <p id="request-help" className="mt-0.5 text-sm text-slate-600">
                Paste one client message from an email, chat or meeting notes, exactly as you received it.
              </p>
            </div>
            <Tooltip text="Try BriefReady using an example client message" align="end">
              {(tipId) => (
                <Button variant="secondary" size="sm" icon={FileText} onClick={onLoadSample} disabled={loading} aria-describedby={tipId}>
                  Use sample request
                </Button>
              )}
            </Tooltip>
          </div>
          <textarea
            id="request-input"
            value={value}
            onChange={(e) => onChange(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) handleSubmit(e)
            }}
            readOnly={loading}
            rows={8}
            placeholder="e.g. “Hi, I need a modern website for my bakery with online ordering. Can you finish it ASAP?”"
            aria-describedby={`request-help request-count request-shortcut${validationError ? ' request-error' : ''}`}
            aria-invalid={Boolean(validationError) || overLimit}
            aria-keyshortcuts="Control+Enter"
            className="mt-4 block min-h-44 w-full resize-y rounded-xl border border-slate-300 bg-slate-50/70 px-4 py-3 text-[15px] leading-relaxed text-slate-900 transition-colors placeholder:text-slate-500 hover:border-slate-400 focus:border-teal-600 focus:bg-white focus:ring-4 focus:ring-teal-600/15 focus:outline-none read-only:opacity-70 aria-[invalid=true]:border-red-500"
          />
          <div className="mt-2 flex flex-wrap items-start justify-between gap-2 text-sm">
            <p id="request-error" className="text-red-700" role={validationError ? 'alert' : undefined}>
              {validationError}
            </p>
            <p
              id="request-count"
              className={`ml-auto tabular-nums ${overLimit ? 'font-medium text-red-700' : nearLimit ? 'text-amber-800' : 'text-slate-500'}`}
            >
              {length.toLocaleString()} / {MAX_REQUEST_CHARS.toLocaleString()} characters
            </p>
          </div>
        </div>
        <div className="mt-2 flex flex-col-reverse gap-3 px-5 pb-4 sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <p id="request-shortcut" className="text-xs text-slate-500">
            Shortcut: press <kbd className="rounded border border-slate-300 bg-slate-50 px-1 font-sans">Ctrl</kbd> +{' '}
            <kbd className="rounded border border-slate-300 bg-slate-50 px-1 font-sans">Enter</kbd> to analyse.
          </p>
          <div className="flex flex-col-reverse gap-2 sm:flex-row">
            <Tooltip text="Remove the current input" className="w-full sm:w-auto">
              {(tipId) => (
                <Button variant="ghost" icon={Eraser} onClick={onClear} disabled={loading || length === 0} aria-describedby={tipId} className="w-full sm:w-auto">
                  Clear
                </Button>
              )}
            </Tooltip>
            <Tooltip text="Find confirmed, unclear, missing and conflicting requirements" align="end" className="w-full sm:w-auto">
              {(tipId) => (
                <Button
                  type="submit"
                  variant="primary"
                  size="lg"
                  icon={loading ? LoaderCircle : Search}
                  disabled={loading || overLimit}
                  aria-describedby={tipId}
                  className={`w-full sm:w-auto ${loading ? '[&>svg]:animate-spin' : ''}`}
                >
                  {loading ? 'Analysing…' : 'Analyse Request'}
                </Button>
              )}
            </Tooltip>
          </div>
        </div>
      </form>
      <div className="px-5 pb-5 sm:px-6 sm:pb-6">
        <PrivacyNotice />
      </div>
    </section>
  )
}
