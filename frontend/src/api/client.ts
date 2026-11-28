export interface HealthResponse {
  status: string
}

/** Standard API error shape from the backend: { code, message }. */
export interface ApiError {
  code: string
  message: string
}

export class ApiRequestError extends Error {
  readonly code: string
  readonly status: number

  constructor(status: number, body: ApiError) {
    super(body.message)
    this.name = 'ApiRequestError'
    this.code = body.code
    this.status = status
  }
}

export async function apiFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(path, {
    credentials: 'include',
    headers: { 'Content-Type': 'application/json', ...(options.headers ?? {}) },
    ...options,
  })

  if (response.status === 204) {
    return undefined as T
  }

  const data = (await response.json().catch(() => null)) as unknown

  if (!response.ok) {
    const error = (data as ApiError | null) ?? { code: 'error', message: 'Greška' }
    throw new ApiRequestError(response.status, error)
  }

  return data as T
}

export async function fetchHealth(): Promise<HealthResponse> {
  return apiFetch<HealthResponse>('/api/v1/health')
}
