// Consistent panel for every workspace section: heading, one-line description,
// actions on the right. Kept flat (no nested cards) to reduce visual noise.
export default function SectionCard({ id, title, icon: Icon, description, actions, children, className = '', headingLevel = 2, info }) {
  const headingId = `${id}-heading`
  const H = `h${headingLevel}`
  return (
    <section id={id} aria-labelledby={headingId} className={`scroll-mt-28 rounded-2xl border border-slate-200/80 bg-white shadow-card ${className}`}>
      <div className="flex flex-wrap items-start justify-between gap-3 px-5 pt-5 pb-3">
        <div className="flex min-w-0 flex-1 basis-60 items-start gap-3">
          {Icon && (
            <span className="mt-0.5 flex size-9 shrink-0 items-center justify-center rounded-xl bg-teal-50 text-teal-700" aria-hidden="true">
              <Icon className="size-[18px]" />
            </span>
          )}
          <div className="min-w-0">
            <div className="flex items-center gap-1">
              <H id={headingId} className="text-base font-semibold text-navy-950">{title}</H>
              {info}
            </div>
            {description && <p className="mt-0.5 text-sm text-slate-600">{description}</p>}
          </div>
        </div>
        {actions && <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div>}
      </div>
      <div className="px-5 pb-5">{children}</div>
    </section>
  )
}
