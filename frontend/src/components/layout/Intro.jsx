import { ArrowDown, ArrowRight, CircleCheck, CircleHelp, CircleX, ListChecks, TriangleAlert } from 'lucide-react'
import { STEPS } from '../../data/steps.js'


const EXAMPLE_ITEMS = [
  { icon: CircleCheck, label: 'Confirmed', text: 'Bakery website', tone: 'text-teal-800 bg-teal-50 ring-teal-600/20' },
  { icon: CircleHelp, label: 'Unclear', text: '“Modern” design', tone: 'text-amber-900 bg-amber-50 ring-amber-600/25' },
  { icon: CircleX, label: 'Missing', text: 'Budget', tone: 'text-rose-800 bg-rose-50 ring-rose-600/20' },
  { icon: TriangleAlert, label: 'Conflict', text: 'Cash only vs pay online', tone: 'text-red-800 bg-red-50 ring-red-600/20' },
]

// Illustrative only: a fixed example, not a real analysis.
function ExampleVisual() {
  return (
    <figure className="relative rounded-2xl border border-slate-200 bg-white p-4 shadow-raised sm:p-5" aria-label="Example: a vague request organised into requirements">
      <figcaption className="absolute -top-2.5 left-4 rounded-full bg-navy-950 px-2.5 py-0.5 text-[11px] font-semibold tracking-wide text-white uppercase">
        Example
      </figcaption>
      <p className="rounded-xl bg-slate-50 p-3 text-sm leading-relaxed text-slate-700 ring-1 ring-slate-200 ring-inset">
        “I need a <mark className="bg-teal-100 px-0.5 text-inherit underline decoration-teal-700 decoration-2 underline-offset-4">website for my bakery</mark>.
        Make it <mark className="bg-amber-100 px-0.5 text-inherit underline decoration-amber-700 decoration-dashed decoration-2 underline-offset-4">modern</mark>.{' '}
        <mark className="bg-red-100 px-0.5 text-inherit underline decoration-red-700 decoration-wavy decoration-2 underline-offset-4">Cash on pickup only</mark>, but customers
        should <mark className="bg-red-100 px-0.5 text-inherit underline decoration-red-700 decoration-wavy decoration-2 underline-offset-4">pay online</mark>.”
      </p>
      <div className="my-2 flex justify-center text-teal-600" aria-hidden="true">
        <ArrowDown className="size-5" />
      </div>
      <ul className="grid grid-cols-2 gap-2">
        {EXAMPLE_ITEMS.map((i) => (
          <li key={i.label} className={`rounded-xl px-3 py-2 ring-1 ring-inset ${i.tone}`}>
            <span className="flex items-center gap-1.5 text-xs font-semibold">
              <i.icon className="size-3.5" aria-hidden="true" />
              {i.label}
            </span>
            <span className="mt-0.5 block text-sm text-navy-950">{i.text}</span>
          </li>
        ))}
      </ul>
    </figure>
  )
}

export default function Intro({ onStart, onSample }) {
  return (
    <section aria-labelledby="intro-heading" className="relative pt-10 pb-8 sm:pt-14">
      <div className="grid items-center gap-10 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
        <div>
          <p className="inline-flex items-center gap-2 rounded-full bg-white px-3 py-1 text-xs font-medium text-teal-800 shadow-card ring-1 ring-slate-200">
            <ListChecks className="size-3.5" aria-hidden="true" />
            Requirement analysis for client projects
          </p>
          <h1 id="intro-heading" className="mt-4 text-[2rem] leading-[1.1] font-bold tracking-tight text-navy-950 sm:text-5xl">
            From vague requests to{' '}
            <span className="bg-gradient-to-r from-teal-700 to-emerald-600 bg-clip-text text-transparent">clear project briefs.</span>
          </h1>
          <p className="mt-4 max-w-xl text-lg text-slate-600">
            Understand what your client actually wants, uncover missing details and build with confidence.
          </p>
          <div className="mt-6 flex flex-col gap-3 sm:flex-row">
            <button
              type="button"
              onClick={onStart}
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-teal-700 px-5 py-3 text-base font-semibold text-white shadow-md shadow-teal-900/20 transition-all hover:bg-teal-800 active:translate-y-px focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-600"
            >
              Analyse a request
              <ArrowRight className="size-4" aria-hidden="true" />
            </button>
            <button
              type="button"
              onClick={onSample}
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-white px-5 py-3 text-base font-medium text-navy-900 shadow-card ring-1 ring-slate-300 ring-inset transition-colors hover:bg-slate-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-600"
            >
              Try the sample request
            </button>
          </div>
          <ol className="mt-8 grid gap-4 sm:grid-cols-3" aria-label="How it works">
            {STEPS.map((step, i) => (
              <li key={step.title} className="flex gap-3 sm:block">
                <span className="flex size-9 shrink-0 items-center justify-center rounded-xl bg-navy-950 text-sm font-semibold text-white sm:mb-2" aria-hidden="true">
                  {i + 1}
                </span>
                <div>
                  <p className="flex items-center gap-1.5 text-sm font-semibold text-navy-950">
                    <span className="sr-only">Step {i + 1}: </span>
                    <step.icon className="size-4 text-teal-700" aria-hidden="true" />
                    {step.title}
                  </p>
                  <p className="mt-0.5 text-sm text-slate-600">{step.text}</p>
                </div>
              </li>
            ))}
          </ol>
        </div>
        <ExampleVisual />
      </div>
    </section>
  )
}
