export interface HealthResponse {
  status: string
}

/** Standard API error shape from the backend: { code, message }. */
export interface ApiError {
  code: string
  message: string
}

export async function fetchHealth(): Promise<HealthResponse> {
  const res = await fetch('/api/v1/health')
  if (!res.ok) {
    throw new Error(`Health check failed: ${res.status}`)
  }
  return (await res.json()) as HealthResponse
}
