import { useCallback, useEffect, useRef, useState } from 'react'
import type { SearchResponse } from './types'
import { search } from './api'
import { ApiFailure, isAbortError } from './errors'
import { MAX_QUERY_LENGTH } from './constants'

export type SearchStatus = 'idle' | 'reading' | 'done' | 'error'
export type SearchError = {
  kind: 'ratelimit' | 'server'
  message: string
  requestId: string
}

export function useSearch() {
  const [status, setStatus] = useState<SearchStatus>('idle')
  const [response, setResponse] = useState<SearchResponse | null>(null)
  const [error, setError] = useState<SearchError | null>(null)
  const [validation, setValidation] = useState<string | null>(null)
  const [elapsed, setElapsed] = useState(0)
  const [retryIn, setRetryIn] = useState(0)
  const [lastQuery, setLastQuery] = useState('')

  const controllerRef = useRef<AbortController | null>(null)
  const elapsedTimer = useRef<number | null>(null)
  const retryTimer = useRef<number | null>(null)

  const stopElapsed = useCallback(() => {
    if (elapsedTimer.current !== null) {
      window.clearInterval(elapsedTimer.current)
      elapsedTimer.current = null
    }
  }, [])

  const startRetryCountdown = useCallback((seconds: number) => {
    if (retryTimer.current !== null) window.clearInterval(retryTimer.current)
    const end = Date.now() + seconds * 1000
    setRetryIn(seconds)
    retryTimer.current = window.setInterval(() => {
      const left = Math.max(0, Math.ceil((end - Date.now()) / 1000))
      setRetryIn(left)
      if (left === 0 && retryTimer.current !== null) {
        window.clearInterval(retryTimer.current)
        retryTimer.current = null
      }
    }, 250)
  }, [])

  const run = useCallback(
    async (raw: string) => {
      const q = raw.trim()
      if (!q) {
        setValidation('Describe a Pokémon to search for.')
        return
      }
      if (q.length > MAX_QUERY_LENGTH) {
        setValidation(`Keep it under ${MAX_QUERY_LENGTH} characters. Yours is ${q.length}.`)
        return
      }

      controllerRef.current?.abort()
      const controller = new AbortController()
      controllerRef.current = controller

      stopElapsed()
      const startedAt = Date.now()
      setValidation(null)
      setError(null)
      setResponse(null)
      setElapsed(0)
      setStatus('reading')
      setLastQuery(q)
      elapsedTimer.current = window.setInterval(() => {
        setElapsed(Math.floor((Date.now() - startedAt) / 1000))
      }, 250)

      try {
        const data = await search(q, controller.signal)
        if (controller.signal.aborted) return
        setResponse(data)
        setStatus('done')
      } catch (err) {
        if (controller.signal.aborted || isAbortError(err)) return
        if (err instanceof ApiFailure && err.status === 422) {
          setValidation(err.message)
          setStatus('idle')
        } else if (err instanceof ApiFailure && err.status === 429) {
          setError({ kind: 'ratelimit', message: err.message, requestId: err.requestId })
          startRetryCountdown(err.retryAfter ?? 10)
          setStatus('error')
        } else {
          setError({
            kind: 'server',
            message: err instanceof Error ? err.message : 'Something unexpected happened.',
            requestId: err instanceof ApiFailure ? err.requestId : 'unknown',
          })
          setStatus('error')
        }
      } finally {
        if (controllerRef.current === controller) stopElapsed()
      }
    },
    [startRetryCountdown, stopElapsed],
  )

  const retry = useCallback(() => {
    if (lastQuery) void run(lastQuery)
  }, [lastQuery, run])

  useEffect(() => {
    return () => {
      controllerRef.current?.abort()
      stopElapsed()
      if (retryTimer.current !== null) window.clearInterval(retryTimer.current)
    }
  }, [stopElapsed])

  return { status, response, error, validation, elapsed, retryIn, lastQuery, run, retry, setValidation }
}
