import { useRef, type KeyboardEvent } from 'react'
import type { Result } from '../lib/types'
import { ResultCard } from './ResultCard'

const GRID = 'grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-4 lg:grid-cols-4 xl:grid-cols-5'

export function ResultGrid({ results, onOpen }: { results: Result[]; onOpen: (result: Result) => void }) {
  const gridRef = useRef<HTMLUListElement>(null)
  const buttons = useRef<(HTMLButtonElement | null)[]>([])

  function onKeyDown(e: KeyboardEvent<HTMLUListElement>) {
    const current = buttons.current.findIndex((el) => el === document.activeElement)
    if (current < 0 || !gridRef.current) return
    const cols = getComputedStyle(gridRef.current).gridTemplateColumns.split(' ').filter(Boolean).length || 1
    const moves: Record<string, number> = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: cols, ArrowUp: -cols }
    const delta = moves[e.key]
    if (delta === undefined) return
    const next = current + delta
    if (next < 0 || next >= results.length) return
    e.preventDefault()
    buttons.current[next]?.focus()
  }

  return (
    <ul ref={gridRef} onKeyDown={onKeyDown} aria-label="Search results" className={GRID}>
      {results.map((result, i) => (
        <li key={result.image_id}>
          <ResultCard
            result={result}
            index={i}
            onOpen={onOpen}
            buttonRef={(el) => {
              buttons.current[i] = el
            }}
          />
        </li>
      ))}
    </ul>
  )
}

export function SkeletonGrid() {
  return (
    <ul aria-hidden="true" className={GRID}>
      {Array.from({ length: 10 }, (_, i) => (
        <li key={i} className="flex flex-col gap-3 rounded-2xl border border-line bg-surface p-2.5">
          <div className="shimmer aspect-square rounded-xl" />
          <div className="flex flex-col gap-2 px-1 pb-1">
            <div className="shimmer h-2.5 w-2/3 rounded-full" />
            <div className="shimmer h-2.5 w-1/2 rounded-full" />
          </div>
        </li>
      ))}
    </ul>
  )
}
