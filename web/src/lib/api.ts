import type { ApiError, ImageLabels, Ready, SearchResponse } from './types'
import { ApiFailure, isAbortError } from './errors'
import { RESULT_LIMIT } from './constants'
import { isMock, mockImageUrl, mockLabels, mockReady, mockSearch } from './mock'

export function imageUrl(id: number): string {
  return isMock() ? mockImageUrl(id) : `/v1/images/${id}`
}

function parseRetryAfter(header: string | null): number | null {
  if (!header) return null
  const seconds = Number.parseInt(header, 10)
  return Number.isFinite(seconds) && seconds > 0 ? seconds : null
}

async function getJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  let res: Response
  try {
    res = await fetch(path, { signal, headers: { Accept: 'application/json' } })
  } catch (err) {
    if (isAbortError(err)) throw err
    throw new ApiFailure(0, 'network_error', 'Could not reach the search server. Check your connection and try again.', 'none', null)
  }

  if (!res.ok) {
    let body: Partial<ApiError> | null = null
    try {
      body = (await res.json()) as Partial<ApiError>
    } catch {
      body = null
    }
    throw new ApiFailure(
      res.status,
      body?.error?.code ?? 'http_error',
      body?.error?.message ?? `Request failed with status ${res.status}.`,
      body?.error?.request_id ?? 'unknown',
      parseRetryAfter(res.headers.get('Retry-After')),
    )
  }

  return (await res.json()) as T
}

export function search(q: string, signal: AbortSignal, limit = RESULT_LIMIT): Promise<SearchResponse> {
  if (isMock()) return mockSearch(q, signal)
  const params = new URLSearchParams({ q, limit: String(limit) })
  return getJson<SearchResponse>(`/v1/search?${params.toString()}`, signal)
}

export function labels(id: number, signal: AbortSignal): Promise<ImageLabels> {
  if (isMock()) return mockLabels(id, signal)
  return getJson<ImageLabels>(`/v1/images/${id}/labels`, signal)
}

export function ready(signal: AbortSignal): Promise<Ready> {
  if (isMock()) return mockReady()
  return getJson<Ready>('/readyz', signal)
}
