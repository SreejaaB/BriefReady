import { useRef } from 'react'
import { ClipboardList, LayoutDashboard, ListTree, MessagesSquare } from 'lucide-react'
import { SECTIONS } from '../../utils/workspace.js'

const META = {
  overview: { label: 'Overview', icon: LayoutDashboard },
  requirements: { label: 'Requirements', icon: ListTree },
  clarify: { label: 'Clarify', icon: MessagesSquare },
  brief: { label: 'Brief', icon: ClipboardList },
}

// Sticky workspace navigation. Switching sections never re-runs the analysis;
// every section stays mounted, so edits and checklist ticks are kept.
export default function WorkspaceTabs({ active, onChange, badges }) {
  const refs = useRef({})
  function onKeyDown(e) {
    const i = SECTIONS.indexOf(active)
    const map = { ArrowRight: 1, ArrowLeft: -1 }
    let next = null
    if (e.key in map) next = SECTIONS[(i + map[e.key] + SECTIONS.length) % SECTIONS.length]
    if (e.key === 'Home') next = SECTIONS[0]
    if (e.key === 'End') next = SECTIONS[SECTIONS.length - 1]
    if (!next) return
    e.preventDefault()
    onChange(next)
    refs.current[next]?.focus()
  }
  return (
    <div className="sticky top-0 z-20 -mx-4 bg-canvas/95 px-4 py-2 backdrop-blur print:hidden sm:-mx-6 sm:px-6">
      <div role="tablist" aria-label="Workspace sections" className="mx-auto grid max-w-7xl grid-cols-4 gap-1 sm:flex sm:gap-2" onKeyDown={onKeyDown}>
        {SECTIONS.map((s) => {
          const { label, icon: Icon } = META[s]
          const selected = active === s
          return (
            <button
              key={s}
              ref={(el) => (refs.current[s] = el)}
              type="button"
              role="tab"
              id={`tab-${s}`}
              aria-selected={selected}
              aria-controls={`panel-${s}`}
              tabIndex={selected ? 0 : -1}
              onClick={() => onChange(s)}
              className="relative flex min-h-11 flex-col items-center justify-center gap-0.5 rounded-xl px-2 py-1.5 text-xs font-medium text-slate-600 transition-colors hover:bg-white hover:text-navy-900 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-teal-600 aria-selected:bg-white aria-selected:text-navy-950 aria-selected:shadow-card aria-selected:ring-1 aria-selected:ring-slate-200 sm:flex-row sm:gap-2 sm:px-4 sm:text-sm"
            >
              <Icon className={`size-4 ${selected ? 'text-teal-700' : ''}`} aria-hidden="true" />
              {label}
              {badges[s] !== undefined && (
                <span className="hidden rounded-full bg-slate-900/5 px-1.5 text-xs tabular-nums sm:inline">{badges[s]}</span>
              )}
            </button>
          )
        })}
      </div>
    </div>
  )
}
