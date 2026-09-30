const CONFIGURED_API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000"
).replace(/\/$/, "")

function apiBaseUrl(): string {
  if (typeof window === "undefined") {
    return CONFIGURED_API_BASE_URL
  }

  const apiUrl = new URL(CONFIGURED_API_BASE_URL)
  const browserHost = window.location.hostname
  const loopbackHosts = new Set(["localhost", "127.0.0.1"])

  if (loopbackHosts.has(apiUrl.hostname) && loopbackHosts.has(browserHost)) {
    apiUrl.hostname = browserHost
  }

  return apiUrl.toString().replace(/\/$/, "")
}

type ErrorPayload = {
  detail?: unknown
  message?: unknown
}

function errorMessage(payload: unknown, fallback: string): string {
  if (!payload || typeof payload !== "object") {
    return fallback
  }

  const { detail, message } = payload as ErrorPayload
  if (typeof detail === "string") {
    return detail
  }
  if (typeof message === "string") {
    return message
  }

  return fallback
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly payload?: unknown
  ) {
    super(message)
    this.name = "ApiError"
  }
}

export async function apiRequest<T>(
  path: string,
  init: RequestInit = {}
): Promise<T> {
  const headers = new Headers(init.headers)
  headers.set("Accept", "application/json")
  if (init.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json")
  }

  let response: Response
  try {
    response = await fetch(`${apiBaseUrl()}${path}`, {
      ...init,
      headers,
      credentials: "include",
      cache: "no-store",
    })
  } catch (error) {
    throw new ApiError(
      error instanceof Error ? error.message : "Unable to reach the API",
      0,
      error
    )
  }

  const payload: unknown = await response.json().catch(() => null)
  if (!response.ok) {
    throw new ApiError(
      errorMessage(payload, `Request failed with status ${response.status}`),
      response.status,
      payload
    )
  }

  return payload as T
}
