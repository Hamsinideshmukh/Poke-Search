import { Check, ShieldCheck } from 'lucide-react'
import type { SearchResponse } from '../lib/types'
import type { SearchStatus } from '../lib/useSearch'
import { Tooltip } from './Tooltip'

type QueryReadingProps = {
  status: SearchStatus
  elapsed: number
  response: SearchResponse | null
}

export function QueryReading({ status, elapsed, response }: QueryReadingProps) {
  return (
    <div className="flex min-h-10 flex-col gap-3 border-y border-line py-3 md:flex-row md:items-center md:justify-between">
      <div aria-live="polite" className="flex flex-wrap items-center gap-2 text-sm">
        {status === 'reading' && (
          <span className="flex items-center gap-2 text-ink">
            <span className="size-2 animate-pulse rounded-full bg-pika" aria-hidden="true" />
            System One is reading your query…
            <span className="font-mono tabular-nums text-pika">{elapsed} s</span>
          </span>
        )}

        {status === 'done' && response && (
          <>
            {response.understood_as.length > 0 ? (
              <>
                <span className="text-muted">Understood as</span>
                {response.understood_as.map((chip) => (
                  <span
                    key={`${chip.question}-${chip.value}`}
                    className="rounded-full border border-pika/40 bg-pika/10 px-3 py-1 text-xs font-medium text-pika"
                  >
                    {chip.label}
                  </span>
                ))}
              </>
            ) : (
              <span className="text-muted">No attributes recognised, ranked by visual similarity only.</span>
            )}
            {response.guardrail.action !== 'allow' && <GuardrailBadge guardrail={response.guardrail} query={response.query} />}
          </>
        )}
      </div>

      {status === 'done' && response && (
        <div className="flex items-center gap-3 text-xs text-muted">
          {response.reader === 'system_one' ? (
            <span className="inline-flex items-center gap-1 text-ink">
              <Check aria-hidden="true" className="size-3.5 text-pika" />
              Read by System One
            </span>
          ) : (
            <span>Read by word matching</span>
          )}
          {response.cached && <span className="font-mono text-volt">cached</span>}
          <span className="font-mono tabular-nums">
            {response.took_ms.siglip + response.took_ms.reader + response.took_ms.ranking} ms
          </span>
        </div>
      )}
    </div>
  )
}

function GuardrailBadge({ guardrail, query }: { guardrail: SearchResponse['guardrail']; query: string }) {
  // The backend reports one action; a query can also have had personal data removed on top of it.
  const removed = query.includes('[redacted]')
  const text =
    guardrail.action === 'redacted'
      ? 'Removed personal data before searching'
      : "Looked like an instruction to the model, so System One didn't read it. Results use word matching and SigLIP." +
        (removed ? ' Personal data was removed too.' : '')

  return (
    <Tooltip
      align="left"
      label={
        <span className="flex flex-col gap-1 font-mono">
          <span>rules: {guardrail.rules.join(', ') || 'none'}</span>
          <span>policy: {guardrail.policy_version}</span>
        </span>
      }
    >
      <span className="inline-flex items-center gap-1.5 rounded-full border border-volt/50 bg-volt/10 px-3 py-1 text-xs text-ink">
        <ShieldCheck aria-hidden="true" className="size-3.5 text-volt" />
        {text}
      </span>
    </Tooltip>
  )
}
