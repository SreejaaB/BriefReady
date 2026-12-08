import { useState } from 'react'
import { Info, ListOrdered, Menu, X } from 'lucide-react'
import Logo from '../common/Logo.jsx'

// Compact product header. Home returns to the start page (an open analysis is
// kept and can be reopened); How it works and About open dialogs.
export default function Header({ onHome, onHowItWorks, onAbout, view }) {
  const [menuOpen, setMenuOpen] = useState(false)
  const items = [
    { label: 'Home', onClick: onHome, current: view === 'home' },
    { label: 'How it works', onClick: onHowItWorks, icon: ListOrdered },
    { label: 'About', onClick: onAbout, icon: Info },
  ]
  const run = (fn) => () => {
    setMenuOpen(false)
    fn()
  }
  return (
    <header className="relative z-30 border-b border-white/10 bg-navy-950 text-white">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-4 sm:px-6">
        <button
          type="button"
          onClick={run(onHome)}
          className="flex items-center gap-2.5 rounded-lg text-left focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-teal-400"
          aria-label="BriefReady, go to home"
        >
          <Logo className="size-9" />
          <span>
            <span className="block text-[17px] leading-tight font-semibold tracking-tight">BriefReady</span>
            <span className="block text-xs leading-tight text-navy-200">Understand First. Build Better.</span>
          </span>
        </button>

        <nav aria-label="Main" className="hidden sm:block">
          <ul className="flex items-center gap-1">
            {items.map((i) => (
              <li key={i.label}>
                <button
                  type="button"
                  onClick={i.onClick}
                  aria-current={i.current ? 'page' : undefined}
                  className="rounded-lg px-3 py-2 text-sm font-medium text-navy-100 transition-colors hover:bg-white/10 hover:text-white focus-visible:outline-2 focus-visible:outline-teal-400 aria-[current=page]:text-white aria-[current=page]:underline aria-[current=page]:decoration-teal-400 aria-[current=page]:decoration-2 aria-[current=page]:underline-offset-8"
                >
                  {i.label}
                </button>
              </li>
            ))}
          </ul>
        </nav>

        <button
          type="button"
          className="inline-flex size-10 items-center justify-center rounded-lg text-navy-100 hover:bg-white/10 focus-visible:outline-2 focus-visible:outline-teal-400 sm:hidden"
          aria-expanded={menuOpen}
          aria-controls="mobile-menu"
          aria-label={menuOpen ? 'Close menu' : 'Open menu'}
          onClick={() => setMenuOpen((o) => !o)}
        >
          {menuOpen ? <X className="size-5" aria-hidden="true" /> : <Menu className="size-5" aria-hidden="true" />}
        </button>
      </div>
      {menuOpen && (
        <nav id="mobile-menu" aria-label="Main" className="border-t border-white/10 px-4 pb-3 sm:hidden">
          <ul className="flex flex-col pt-2">
            {items.map((i) => (
              <li key={i.label}>
                <button
                  type="button"
                  onClick={run(i.onClick)}
                  aria-current={i.current ? 'page' : undefined}
                  className="w-full rounded-lg px-3 py-3 text-left text-sm font-medium text-navy-100 hover:bg-white/10 focus-visible:outline-2 focus-visible:outline-teal-400"
                >
                  {i.label}
                </button>
              </li>
            ))}
          </ul>
        </nav>
      )}
    </header>
  )
}
