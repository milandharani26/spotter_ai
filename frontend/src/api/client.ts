import type { ApiErrorBody } from './types'

/** Empty in dev (Vite proxy); the deployed API origin in production. */
export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '')

export class ApiError extends Error {
  readonly code: string
  readonly status: number
  readonly field?: string
  readonly fields?: Record<string, string>
  readonly retryAfterS?: number

  constructor(
    message: string,
    options: {
      code: string
      status: number
      field?: string
      fields?: Record<string, string>
      retryAfterS?: number
    },
  ) {
    super(message)
    this.name = 'ApiError'
    this.code = options.code
    this.status = options.status
    this.field = options.field
    this.fields = options.fields
    this.retryAfterS = options.retryAfterS
  }

  /** Errors worth an automatic/explicit retry (network, upstream, rate limit). */
  get isTransient(): boolean {
    return this.status === 0 || this.status >= 500
  }
}

function flattenFields(
  fields: ApiErrorBody['error']['fields'],
): Record<string, string> | undefined {
  if (!fields) return undefined
  return Object.fromEntries(
    Object.entries(fields).map(([key, value]) => [
      key,
      Array.isArray(value) ? (value[0] ?? '') : value,
    ]),
  )
}

function isErrorBody(value: unknown): value is ApiErrorBody {
  return (
    typeof value === 'object' &&
    value !== null &&
    'error' in value &&
    typeof (value as ApiErrorBody).error?.message === 'string'
  )
}

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      headers: { Accept: 'application/json', ...init?.headers },
    })
  } catch (cause) {
    if (cause instanceof DOMException && cause.name === 'AbortError') throw cause
    throw new ApiError("Can't reach the server. Check your connection and try again.", {
      code: 'network_error',
      status: 0,
    })
  }

  const body: unknown = await response.json().catch(() => null)
  if (response.ok) return body as T

  if (isErrorBody(body)) {
    const { code, message, field, fields, retry_after_s } = body.error
    throw new ApiError(message, {
      code,
      status: response.status,
      field,
      fields: flattenFields(fields),
      retryAfterS: retry_after_s,
    })
  }
  throw new ApiError(`Unexpected server response (HTTP ${response.status}).`, {
    code: 'unexpected_response',
    status: response.status,
  })
}
