import { useEffect, useId, useRef, useState, type KeyboardEvent } from 'react'
import { ArrowRight, ChevronDown, ChevronUp, X } from 'lucide-react'
import type { Result } from '../lib/types'
import { useLabels } from '../lib/useLabels'
import { ScoreBar, Thumb } from './ResultCard'

const FOCUSABLE = 'button:not([disabled]), a[href], [tabindex]:not([tabindex="-1"])'

export function DetailSheet({ result, onClose }: { result: Result; onClose: () => void }) {
  const ids = [result.image_id, ...result.similar_ids]
  const [active, setActive] = useState(0)
  const activeId = ids[active] ?? result.image_id
  const labels = useLabels(activeId)
  const panelRef = useRef<HTMLDivElement>(null)
  const closeRef = useRef<HTMLButtonElement>(null)
  const titleId = useId()
  const watermark = result.why[0]?.label ?? 'match'

  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null
    const overflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    closeRef.current?.focus()
    return () => {
      document.body.style.overflow = overflow
      previous?.focus()
    }
  }, [])

  function onKeyDown(e: KeyboardEvent<HTMLDivElement>) {
    if (e.key === 'Escape') {
      e.stopPropagation()
      onClose()
      return
    }
    if (e.key !== 'Tab' || !panelRef.current) return
    const items = Array.from(panelRef.current.querySelectorAll<HTMLElement>(FOCUSABLE))
    const first = items[0]
    const last = items[items.length - 1]
    if (!first || !last) return
    if (e.shiftKey && document.activeElement === first) {
      e.preventDefault()
      last.focus()
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault()
      first.focus()
    }
  }

  return (
    <div className="fixed inset-0 z-50" onKeyDown={onKeyDown}>
      <div className="absolute inset-0 animate-fade bg-night/75 backdrop-blur-sm" onClick={onClose} aria-hidden="true" />
      <div
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        className="absolute inset-y-0 right-0 flex w-full max-w-4xl animate-sheet flex-col gap-6 overflow-y-auto border-l border-line bg-night p-4 sm:p-6"
      >
        <div className="flex items-center justify-between">
          <span className="text-xs uppercase tracking-[0.25em] text-muted">Pokédex entry</span>
          <button
            ref={closeRef}
            type="button"
            onClick={onClose}
            aria-label="Close details"
            className="inline-flex size-10 items-center justify-center rounded-full border border-line text-ink transition hover:border-pika focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-pika"
          >
            <X aria-hidden="true" className="size-4" />
          </button>
        </div>

        <section className="relative shrink-0 overflow-hidden rounded-3xl border border-line bg-surface p-5 sm:p-7">
          <span aria-hidden="true" className="absolute -top-10 left-24 size-20 rounded-full bg-cheek" />
          <span aria-hidden="true" className="absolute -bottom-10 left-10 size-16 rounded-full bg-cheek/70" />
          <span
            aria-hidden="true"
            className="pointer-events-none absolute inset-0 flex select-none items-center justify-center whitespace-nowrap font-display text-[clamp(4rem,14vw,9rem)] font-extrabold uppercase text-ink opacity-[0.05]"
          >
            {watermark}
          </span>

          <div className="relative flex flex-col gap-6 md:flex-row md:items-stretch">
            <div aria-hidden="true" className="hidden flex-col items-center justify-between gap-4 py-2 text-muted md:flex">
              <Dots />
              <span className="text-[10px] uppercase tracking-[0.3em] [writing-mode:vertical-rl] rotate-180">Image</span>
              <span className="w-px flex-1 bg-line" />
              <span className="text-[10px] uppercase tracking-[0.3em] [writing-mode:vertical-rl] rotate-180">Why</span>
              <Dots />
            </div>

            <div className="flex flex-col gap-5 sm:flex-row md:flex-1">
              <div className="group relative aspect-square w-full shrink-0 rounded-2xl bg-surface-2 sm:w-64">
                <Thumb id={activeId} alt={`Result ${result.rank}${active > 0 ? `, similar image ${active}` : ''}`} />
                <span className="absolute left-3 top-3 rounded-full bg-pika px-2 py-0.5 font-mono text-xs font-bold text-night">
                  #{result.rank}
                </span>
              </div>

              <div className="flex min-w-0 flex-1 flex-col gap-5">
                <div className="flex flex-col gap-1">
                  <h2 id={titleId} className="flex items-center gap-3 font-display text-3xl font-extrabold uppercase tracking-tight text-ink">
                    Result #{result.rank}
                    <span aria-hidden="true" className="h-0.5 w-8 bg-cheek" />
                  </h2>
                  <p className="font-mono text-xs text-muted">Image {activeId}</p>
                </div>

                <div className="flex flex-col gap-3">
                  <h3 className="text-xs uppercase tracking-[0.2em] text-muted">Why it matched</h3>
                  {result.why.length ? (
                    result.why.map((reason) => <ScoreBar key={reason.label} label={reason.label} score={reason.score} />)
                  ) : (
                    <p className="text-sm text-muted">Ranked by overall visual similarity.</p>
                  )}
                </div>

                <div className="flex flex-col gap-2">
                  <h3 className="text-xs uppercase tracking-[0.2em] text-muted">How it ranked</h3>
                  <div className="flex flex-wrap items-center gap-2 font-mono text-xs">
                    <span className="rounded-md bg-volt px-2.5 py-1 text-ink">SigLIP #{result.ranks.siglip}</span>
                    <span className="rounded-md bg-volt px-2.5 py-1 text-ink">
                      System One {result.ranks.system_one ? `#${result.ranks.system_one}` : '—'}
                    </span>
                    <ArrowRight aria-hidden="true" className="size-3.5 text-muted" />
                    <span className="rounded-md bg-pika px-2.5 py-1 font-bold text-night">fused #{result.rank}</span>
                  </div>
                </div>
              </div>
            </div>

            {ids.length > 1 && (
              <div className="flex flex-row items-center gap-2 md:flex-col">
                <span className="text-[10px] uppercase tracking-[0.2em] text-muted md:mb-1">Similar</span>
                <button
                  type="button"
                  onClick={() => setActive((a) => Math.max(0, a - 1))}
                  disabled={active === 0}
                  aria-label="Previous image"
                  className="inline-flex size-8 items-center justify-center rounded-full text-ink transition hover:bg-line disabled:opacity-30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-pika"
                >
                  <ChevronUp aria-hidden="true" className="size-4 -rotate-90 md:rotate-0" />
                </button>
                <ul className="flex flex-row gap-2 md:flex-col">
                  {ids.map((id, i) => (
                    <li key={id}>
                      <button
                        type="button"
                        onClick={() => setActive(i)}
                        aria-label={i === 0 ? 'Show main image' : `Show similar image ${i}`}
                        aria-pressed={i === active}
                        className={`group block size-14 overflow-hidden rounded-xl border-2 transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-pika ${
                          i === active ? 'border-pika bg-volt' : 'border-line bg-surface-2 hover:border-muted'
                        }`}
                      >
                        <Thumb id={id} alt="" className="p-1" />
                      </button>
                    </li>
                  ))}
                </ul>
                <button
                  type="button"
                  onClick={() => setActive((a) => Math.min(ids.length - 1, a + 1))}
                  disabled={active === ids.length - 1}
                  aria-label="Next image"
                  className="inline-flex size-8 items-center justify-center rounded-full text-ink transition hover:bg-line disabled:opacity-30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-pika"
                >
                  <ChevronDown aria-hidden="true" className="size-4 -rotate-90 md:rotate-0" />
                </button>
              </div>
            )}
          </div>
        </section>

        <section className="flex shrink-0 flex-col gap-3 pb-4">
          <h3 className="font-display text-lg font-semibold text-ink">What System One saw in this image</h3>
          {labels.status === 'loading' && (
            <div className="grid gap-x-8 gap-y-3 sm:grid-cols-2" aria-hidden="true">
              {Array.from({ length: 8 }, (_, i) => (
                <div key={i} className="shimmer h-8 rounded-lg" />
              ))}
            </div>
          )}
          {labels.status === 'failed' && <p className="text-sm text-cheek">{labels.message}</p>}
          {labels.status === 'ok' && labels.data && (
            <dl className="grid gap-x-8 sm:grid-cols-2">
              {labels.data.labels.map((row) => (
                <div key={row.question} className="flex flex-col gap-1.5 border-b border-line py-2.5">
                  <div className="flex items-baseline justify-between gap-3">
                    <dt className="text-sm text-muted">{row.question.replace(/_/g, ' ')}</dt>
                    <dd className={`text-sm font-medium ${row.answer === 'no' ? 'text-muted' : 'text-ink'}`}>{row.answer}</dd>
                  </div>
                  <div className="h-0.5 overflow-hidden rounded-full bg-line" aria-hidden="true">
                    <div className="h-full bg-volt" style={{ width: `${Math.round(row.p * 100)}%` }} />
                  </div>
                </div>
              ))}
            </dl>
          )}
        </section>
      </div>
    </div>
  )
}

function Dots() {
  return (
    <span className="flex flex-col gap-1">
      <span className="size-1 rounded-full bg-ink" />
      <span className="size-1 rounded-full bg-ink" />
      <span className="size-1 rounded-full bg-ink" />
    </span>
  )
}
