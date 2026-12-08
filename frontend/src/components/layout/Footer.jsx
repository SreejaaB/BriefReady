import BackendStatus from '../BackendStatus.jsx'
import Logo from '../common/Logo.jsx'

export default function Footer({ onAbout }) {
  return (
    <footer className="mt-16 border-t border-slate-200 bg-white">
      <div className="mx-auto flex max-w-7xl flex-col gap-3 px-4 py-6 text-sm text-slate-600 sm:flex-row sm:items-center sm:justify-between sm:px-6">
        <div className="flex items-center gap-2.5">
          <Logo className="size-6" />
          <p>
            <span className="font-medium text-navy-950">BriefReady</span>
            <span className="text-slate-400"> · </span>
            <button type="button" onClick={onAbout} className="rounded text-left hover:text-navy-900 hover:underline focus-visible:outline-2 focus-visible:outline-teal-600">
              Built by Team Marvel for CodeCrafters India 2026
            </button>
          </p>
        </div>
        <BackendStatus />
      </div>
    </footer>
  )
}
