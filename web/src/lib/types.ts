export type Chip = { question: string; value: string; label: string }
export type Reason = { label: string; score: number }

export type Result = {
  image_id: number
  rank: number
  similar_count: number
  similar_ids: number[]
  why: Reason[]
  ranks: { siglip: number; system_one?: number }
}

export type GuardrailAction = 'allow' | 'redacted' | 'model_skipped'

export type SearchResponse = {
  query: string
  reader: 'system_one' | 'words'
  understood_as: Chip[]
  degraded: boolean
  degraded_reason: string | null
  weak_matches: boolean
  cached: boolean
  guardrail: { action: GuardrailAction; rules: string[]; policy_version: string }
  took_ms: { siglip: number; reader: number; ranking: number }
  results: Result[]
}

export type ImageLabels = {
  image_id: number
  labels: { question: string; answer: string; p: number }[]
}

export type Ready = {
  ready: boolean
  images: number
  system_one: boolean
  warm_up: 'off' | 'running' | 'done'
  warmed_queries: number
  label_version: string
  question_version: number
  guardrail_policy: string
}

export type ApiError = { error: { code: string; message: string; request_id: string } }
