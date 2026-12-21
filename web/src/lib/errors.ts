export class ApiFailure extends Error {
  readonly status: number
  readonly code: string
  readonly requestId: string
  readonly retryAfter: number | null

  constructor(status: number, code: string, message: string, requestId: string, retryAfter: number | null) {
    super(message)
    this.name = 'ApiFailure'
    this.status = status
    this.code = code
    this.requestId = requestId
    this.retryAfter = retryAfter
  }
}

export function isAbortError(err: unknown): boolean {
  return err instanceof DOMException && err.name === 'AbortError'
}
