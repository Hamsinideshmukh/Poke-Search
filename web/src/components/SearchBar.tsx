import type { RefObject } from 'react'
import { Search, Zap } from 'lucide-react'
import { COUNTER_THRESHOLD, EXAMPLE_QUERIES, MAX_QUERY_LENGTH } from '../lib/constants'

type SearchBarProps = {
  value: string
  onChange: (value: string) => void
  onSubmit: (value: string) => void
  reading: boolean
  retryIn: number
  validation: string | null
  inputRef: RefObject<HTMLInputElement | null>
}

export function SearchBar({ value, onChange, onSubmit, reading, retryIn, validation, inputRef }: SearchBarProps) {
  const length = value.trim().length
  const over = length > MAX_QUERY_LENGTH
  const blocked = retryIn > 0
  const errorId = 'search-error'

  return (
    <div className="flex w-full flex-col gap-4">
      <form
        role="search"
        onSubmit={(e) => {
          e.preventDefault()
          if (!blocked) onSubmit(value)
        }}
        className="flex flex-col gap-2"
      >
        <label htmlFor="search-input" className="sr-only">
          Describe a Pokémon
        </label>
        <div className="flex items-center gap-2 rounded-3xl border border-line bg-surface/80 p-2 pl-5 shadow-2xl shadow-night/50 backdrop-blur transition-colors focus-within:border-pika">
          <Search aria-hidden="true" className="size-5 shrink-0 text-muted" />
          <input
            ref={inputRef}
            id="search-input"
            type="search"
            autoComplete="off"
            spellCheck={false}
            value={value}
            onChange={(e) => onChange(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && (e.nativeEvent.isComposing || e.keyCode === 229)) e.preventDefault()
            }}
            placeholder="Describe a Pokémon… e.g. a round yellow pokemon"
            aria-invalid={Boolean(validation) || over}
            aria-describedby={validation ? errorId : undefined}
            className="min-w-0 flex-1 bg-transparent py-3 text-base text-ink placeholder:text-muted focus:outline-none [&::-webkit-search-cancel-button]:hidden"
          />
          {length > COUNTER_THRESHOLD && (
            <span className={`font-mono text-xs tabular-nums ${over ? 'text-cheek' : 'text-muted'}`}>
              {length}/{MAX_QUERY_LENGTH}
            </span>
          )}
          <button
            type="submit"
            disabled={blocked}
            className={`inline-flex h-12 shrink-0 items-center gap-2 rounded-2xl bg-pika px-4 font-display text-sm font-semibold text-night transition hover:brightness-105 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-pika focus-visible:ring-offset-2 focus-visible:ring-offset-night disabled:cursor-not-allowed disabled:opacity-50 sm:px-5 ${
              reading ? 'animate-spark' : ''
            }`}
          >
            <Zap aria-hidden="true" className={`size-4 fill-night ${reading ? 'animate-flicker' : ''}`} />
            <span className="font-mono tabular-nums sm:font-display">{blocked ? `${retryIn}s` : 'Search'}</span>
          </button>
        </div>
        {validation && (
          <p id={errorId} className="pl-5 text-sm text-cheek">
            {validation}
          </p>
        )}
      </form>

      <div className="flex flex-wrap items-center gap-2">
        <span className="pl-1 text-xs uppercase tracking-[0.2em] text-muted">Try</span>
        {EXAMPLE_QUERIES.map((example) => (
          <button
            key={example}
            type="button"
            onClick={() => onSubmit(example)}
            className="rounded-full border border-line bg-surface/50 px-3 py-1.5 text-sm text-muted transition hover:border-pika hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-pika"
          >
            {example}
          </button>
        ))}
      </div>
    </div>
  )
}
