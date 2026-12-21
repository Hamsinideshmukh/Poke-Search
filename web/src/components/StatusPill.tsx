import type { ReadyState } from '../lib/useReady'
import { DATASET_SIZE } from '../lib/constants'
import { Tooltip } from './Tooltip'

export function StatusPill({ state }: { state: ReadyState }) {
  const { status, data } = state

  let dot = 'bg-muted'
  let text = 'Connecting…'
  if (status === 'ok' && data) {
    dot = data.system_one ? 'bg-emerald-400' : 'bg-amber-400'
    text = data.system_one ? 'System One ready' : 'Word matching only'
  } else if (status === 'failed') {
    dot = 'bg-cheek'
    text = 'Offline'
  }

  const detail = data
    ? `${data.images.toLocaleString()} images · labels ${data.label_version} · guardrail policy ${data.guardrail_policy}`
    : `${DATASET_SIZE.toLocaleString()} images · waiting for the server`

  return (
    <Tooltip label={detail}>
      <span className="inline-flex items-center gap-2 rounded-full border border-line bg-surface/70 px-3 py-1.5 text-xs text-muted backdrop-blur">
        <span className={`size-2 rounded-full ${dot} ${status === 'loading' ? 'animate-pulse' : ''}`} />
        <span className="text-ink">{text}</span>
      </span>
    </Tooltip>
  )
}
