import { useEffect, useState } from 'react'
import type { ImageLabels } from './types'
import { labels } from './api'
import { isAbortError } from './errors'

export type LabelsState = { status: 'loading' | 'ok' | 'failed'; data: ImageLabels | null; message: string | null }

export function useLabels(imageId: number): LabelsState {
  const [state, setState] = useState<LabelsState>({ status: 'loading', data: null, message: null })

  useEffect(() => {
    const controller = new AbortController()
    setState({ status: 'loading', data: null, message: null })
    labels(imageId, controller.signal)
      .then((data) => setState({ status: 'ok', data, message: null }))
      .catch((err: unknown) => {
        if (isAbortError(err)) return
        setState({ status: 'failed', data: null, message: err instanceof Error ? err.message : 'Could not load labels.' })
      })
    return () => controller.abort()
  }, [imageId])

  return state
}
