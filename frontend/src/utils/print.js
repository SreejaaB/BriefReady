// Print only the project brief (see #brief-print in index.css).
export function printBrief() {
  const root = document.documentElement
  const done = () => {
    delete root.dataset.print
    window.removeEventListener('afterprint', done)
  }
  root.dataset.print = 'brief'
  window.addEventListener('afterprint', done)
  window.print()
}
