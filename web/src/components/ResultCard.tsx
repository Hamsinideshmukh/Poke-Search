import { useState } from 'react'
import type { Result } from '../lib/types'
import { imageUrl } from '../lib/api'

type ResultCardProps = {
  result: Result
  index: number
  onOpen: (result: Result) => void
  buttonRef: (el: HTMLButtonElement | null) => void
}

export function ResultCard({ result, index, onOpen, buttonRef }: ResultCardProps) {
  const reasons = result.why.slice(0, 2)
  return (
    <button
      ref={buttonRef}
      type="button"
      onClick={() => onOpen(result)}
      style={{ animationDelay: `${index * 30}ms` }}
      aria-label={`Result ${result.rank}${reasons.length ? `, matched ${reasons.map((r) => r.label).join(' and ')}` : ''}`}
      className="group relative flex w-full animate-rise flex-col gap-3 rounded-2xl border border-line bg-surface p-2.5 text-left transition duration-200 hover:-translate-y-0.5 hover:border-pika focus-visible:-translate-y-0.5 focus-visible:border-pika focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-pika/40"
    >
      <div className="relative aspect-square overflow-hidden rounded-xl bg-surface-2">
        <Thumb id={result.image_id} alt={`Result ${result.rank}`} />
        <span className="absolute left-2 top-2 rounded-full bg-pika px-2 py-0.5 font-mono text-xs font-bold text-night">
          #{result.rank}
        </span>
        {result.similar_count > 0 && (
          <span className="absolute bottom-2 right-2 rounded-full border border-line bg-night/80 px-2 py-0.5 font-mono text-[11px] text-muted backdrop-blur">
            +{result.similar_count} similar
          </span>
        )}
      </div>
      <div className="flex flex-col gap-2 px-1 pb-1">
        {reasons.length ? (
          reasons.map((reason) => <ScoreBar key={reason.label} label={reason.label} score={reason.score} compact />)
        ) : (
          <span className="text-xs text-muted">Visual match</span>
        )}
      </div>
    </button>
  )
}

export function ScoreBar({ label, score, compact = false }: { label: string; score: number; compact?: boolean }) {
  const pct = Math.round(Math.min(1, Math.max(0, score)) * 100)
  return (
    <div className="flex flex-col gap-1">
      <div className="flex items-center justify-between gap-2">
        <span className={`truncate text-ink ${compact ? 'text-xs' : 'text-sm'}`}>{label}</span>
        <span className="font-mono text-[11px] tabular-nums text-muted">{score.toFixed(2)}</span>
      </div>
      <div className="h-1 overflow-hidden rounded-full bg-line" aria-hidden="true">
        <div className="h-full rounded-full bg-pika" style={{ width: `${pct}%` }} />
      </div>
    </div>
  )
}

export function Thumb({ id, alt, className = '' }: { id: number; alt: string; className?: string }) {
  const [failedId, setFailedId] = useState<number | null>(null)
  if (failedId === id) {
    return (
      <div role="img" aria-label={`${alt} (image unavailable)`} className={`flex size-full items-center justify-center ${className}`}>
        <svg viewBox="0 0 48 48" className="size-1/3 text-line" fill="none" stroke="currentColor" strokeWidth="2.5" aria-hidden="true">
          <circle cx="24" cy="24" r="20" />
          <path d="M4 24h14M30 24h14" />
          <circle cx="24" cy="24" r="6" />
        </svg>
      </div>
    )
  }
  return (
    <img
      src={imageUrl(id)}
      alt={alt}
      loading="lazy"
      decoding="async"
      onError={() => setFailedId(id)}
      className={`size-full object-contain transition-transform duration-300 group-hover:scale-[1.03] ${className || 'p-3'}`}
    />
  )
}
