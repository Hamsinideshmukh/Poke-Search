import { Info, RotateCcw, Timer } from 'lucide-react'
import type { SearchResponse } from '../lib/types'
import type { SearchError } from '../lib/useSearch'

export function Notices({ response }: { response: SearchResponse }) {
  // A degraded search is shown only by the quiet "Read by word matching" label in the reading strip.
  if (!response.weak_matches) return null
  return (
    <div className="flex flex-col gap-2">
      {response.weak_matches && (
        <p className="flex items-start gap-2 rounded-2xl border border-volt/40 bg-volt/10 px-4 py-2.5 text-sm text-ink">
          <Info aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-volt" />
          Nothing matched closely. These are the closest images.
        </p>
      )}
    </div>
  )
}

type ErrorPanelProps = { error: SearchError; retryIn: number; onRetry: () => void }

export function ErrorPanel({ error, retryIn, onRetry }: ErrorPanelProps) {
  if (error.kind === 'ratelimit') {
    return (
      <div role="status" className="flex items-center gap-3 rounded-3xl border border-line bg-surface p-6 text-ink">
        <Timer aria-hidden="true" className="size-5 shrink-0 text-pika" />
        <p className="text-sm leading-relaxed">
          {retryIn > 0 ? (
            <>
              Too many new searches. Try again in <span className="font-mono tabular-nums text-pika">{retryIn} s</span>
            </>
          ) : (
            'You can search again now.'
          )}
          <span className="block text-muted">The example searches are cached and still work.</span>
        </p>
      </div>
    )
  }

  return (
    <div role="alert" className="relative flex flex-col items-start gap-3 overflow-hidden rounded-3xl border border-line bg-surface p-6">
      <span aria-hidden="true" className="absolute -right-6 -top-6 size-16 rounded-full bg-cheek/80" />
      <h2 className="font-display text-xl font-semibold text-ink">Something went wrong</h2>
      <p className="text-sm leading-relaxed text-muted">{error.message}</p>
      <p className="font-mono text-xs text-muted">Request ID: {error.requestId}</p>
      <button
        type="button"
        onClick={onRetry}
        className="mt-1 inline-flex items-center gap-2 rounded-xl border border-line px-4 py-2 text-sm text-ink transition hover:border-pika focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-pika"
      >
        <RotateCcw aria-hidden="true" className="size-4" />
        Retry
      </button>
    </div>
  )
}
