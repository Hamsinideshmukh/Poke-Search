import { useEffect, useState } from 'react'
import type { Ready } from './types'
import { ready } from './api'
import { isAbortError } from './errors'

export type ReadyState = { status: 'loading' | 'ok' | 'failed'; data: Ready | null }

export function useReady(): ReadyState {
  const [state, setState] = useState<ReadyState>({ status: 'loading', data: null })

  useEffect(() => {
    const controller = new AbortController()
    ready(controller.signal)
      .then((data) => setState({ status: 'ok', data }))
      .catch((err: unknown) => {
        if (!isAbortError(err)) setState({ status: 'failed', data: null })
      })
    return () => controller.abort()
  }, [])

  return state
}
