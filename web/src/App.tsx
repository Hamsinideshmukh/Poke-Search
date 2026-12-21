import { useEffect, useRef, useState } from 'react'
import type { Result } from './lib/types'
import { useSearch } from './lib/useSearch'
import { useReady } from './lib/useReady'
import { DATASET_SIZE } from './lib/constants'
import { Backdrop } from './components/Backdrop'
import { StatusPill } from './components/StatusPill'
import { SearchBar } from './components/SearchBar'
import { QueryReading } from './components/QueryReading'
import { ErrorPanel, Notices } from './components/Notices'
import { ResultGrid, SkeletonGrid } from './components/ResultGrid'
import { DetailSheet } from './components/DetailSheet'
import { PokeBall } from './components/PokeBall'

function initialQuery(): string {
  return new URLSearchParams(window.location.search).get('q') ?? ''
}

export default function App() {
  const [query, setQuery] = useState(initialQuery)
  const [selected, setSelected] = useState<Result | null>(null)
  const inputRef = useRef<HTMLInputElement>(null)
  const readyState = useReady()
  const { status, response, error, validation, elapsed, retryIn, lastQuery, run, retry, setValidation } = useSearch()

  useEffect(() => {
    const q = initialQuery()
    if (q) void run(q)
  }, [run])

  useEffect(() => {
    if (!lastQuery) return
    const url = new URL(window.location.href)
    url.searchParams.set('q', lastQuery)
    window.history.replaceState(null, '', url)
  }, [lastQuery])

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (e.key !== '/' || selected) return
      const target = e.target as HTMLElement | null
      if (target && (target.tagName === 'INPUT' || target.tagName === 'TEXTAREA' || target.isContentEditable)) return
      e.preventDefault()
      inputRef.current?.focus()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [selected])

  function submit(value: string) {
    setQuery(value)
    setSelected(null)
    void run(value)
  }

  const active = status !== 'idle'
  const watermark =
    response?.understood_as.find((c) => c.question === 'main_colour' || c.question === 'looks_like')?.value.replace(/_/g, ' ') ?? 'search'

  return (
    <div className="relative min-h-dvh overflow-x-hidden bg-night font-sans text-ink">
      <Backdrop word={watermark} home={!active} />

      <div className="relative z-10 flex min-h-dvh flex-col">
        <header className="mx-auto flex w-full max-w-7xl items-center justify-between px-5 py-5 md:px-12">
          <a href="./" className="group flex items-center gap-2 font-display text-xl font-extrabold tracking-tight focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-pika">
            <PokeBall className="size-5 text-[1.1rem] transition-transform duration-500 group-hover:rotate-[360deg] motion-reduce:transition-none" />
            <span>
              <span className="text-pika">Poké</span>Search
            </span>
          </a>
          <StatusPill state={readyState} />
        </header>

        <main
          className={`mx-auto flex w-full max-w-7xl flex-1 flex-col px-5 md:px-12 ${
            active ? 'gap-5 pb-16 pt-4' : 'justify-center pb-28'
          }`}
        >
          <div className={`flex w-full flex-col ${active ? '' : 'mx-auto max-w-2xl gap-8'}`}>
            {!active && (
              <div className="flex flex-col gap-3">
                <p className="flex items-center gap-3 font-mono text-xs uppercase tracking-[0.25em] text-muted">
                  <span className="flex items-center gap-1.5" aria-hidden="true">
                    <span className="size-3.5 rounded-full border-2 border-ink/80 bg-volt shadow-[0_0_10px_var(--color-volt)]" />
                    <span className="size-1.5 animate-pulse rounded-full bg-cheek motion-reduce:animate-none" />
                    <span className="size-1.5 rounded-full bg-pika" />
                    <span className="size-1.5 rounded-full bg-ink/70" />
                  </span>
                  {DATASET_SIZE.toLocaleString()} unlabelled images
                </p>
                <h1 className="text-balance font-display text-4xl font-extrabold leading-tight tracking-tight sm:text-5xl">
                  Describe it. <span className="text-pika">We&apos;ll catch it.</span>
                </h1>
              </div>
            )}
            <SearchBar
              value={query}
              onChange={(v) => {
                setQuery(v)
                if (validation) setValidation(null)
              }}
              onSubmit={submit}
              reading={status === 'reading'}
              retryIn={retryIn}
              validation={validation}
              inputRef={inputRef}
            />
          </div>

          {active && (
            <>
              {(status === 'reading' || status === 'done') && (
                <QueryReading status={status} elapsed={elapsed} response={response} />
              )}
              {status === 'done' && response && <Notices response={response} />}
              {status === 'reading' && <SkeletonGrid />}
              {status === 'done' && response && <ResultGrid results={response.results} onOpen={setSelected} />}
              {status === 'error' && error && <ErrorPanel error={error} retryIn={retryIn} onRetry={retry} />}
            </>
          )}
        </main>

        <footer className="mx-auto flex w-full max-w-7xl flex-wrap items-center justify-between gap-3 px-5 py-6 text-xs text-muted md:px-12">
          <span className="text-pretty">A wild Pokémon appeared. Describe it before it runs away.</span>
          <span className="flex items-center gap-2 font-mono uppercase tracking-[0.2em]">
            <PokeBall className="size-3 text-[0.7rem]" />
            Gotta find &apos;em all
          </span>
        </footer>
      </div>

      {selected && <DetailSheet key={selected.image_id} result={selected} onClose={() => setSelected(null)} />}
    </div>
  )
}
