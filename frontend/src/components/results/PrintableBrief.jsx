import { createPortal } from 'react-dom'

// Print-only copy of the (possibly edited) brief. It sits outside #root so that
// "Print or save as PDF" prints just the brief; on screen it is never shown.
export default function PrintableBrief({ fields, title, analysis }) {
  if (typeof document === 'undefined') return null
  const date = analysis?.generatedAt
    ? new Date(analysis.generatedAt).toLocaleDateString(undefined, { day: 'numeric', month: 'long', year: 'numeric' })
    : ''
  return createPortal(
    <article id="brief-print" aria-hidden="true">
      <div className="bp-brand">
        <span>BriefReady</span>
        <span className="bp-meta">Understand First. Build Better.</span>
      </div>
      <header>
        <p className="bp-kicker">Project brief</p>
        <h1>{title}</h1>
        {date && <p className="bp-meta">Prepared {date}</p>}
        <p className="bp-note">
          AI-assisted draft based on the client’s confirmed requirements. Anything marked “To be confirmed” still needs the client’s
          answer. Review before sharing.
        </p>
      </header>
      {fields.map((f) => (
        <section key={f.id}>
          <h2>{f.id === 'excluded' ? 'Out of scope' : f.label}</h2>
          <p className={/to be confirmed/i.test(f.value) ? 'bp-tbc' : undefined}>{f.value}</p>
        </section>
      ))}
    </article>,
    document.body,
  )
}
