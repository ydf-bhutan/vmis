export type ApiErrorPayload = {
  detail?: unknown
  message?: unknown
}

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number
  ) {
    super(message)
    this.name = "ApiError"
  }
}

export function getApiBaseUrl(): string {
  const configuredBaseUrl = process.env.NEXT_PUBLIC_API_BASE_URL
  const baseUrl =
    configuredBaseUrl ||
    (process.env.NODE_ENV === "development" ? "http://localhost:8000" : null)

  if (!baseUrl) {
    throw new Error(
      "NEXT_PUBLIC_API_BASE_URL must be configured for this deployment"
    )
  }

  let parsedUrl: URL
  try {
    parsedUrl = new URL(baseUrl)
  } catch {
    throw new Error("NEXT_PUBLIC_API_BASE_URL must be an absolute API origin")
  }

  const isLocalDevelopmentHttp =
    process.env.NODE_ENV === "development" &&
    parsedUrl.protocol === "http:" &&
    ["localhost", "127.0.0.1"].includes(parsedUrl.hostname)
  if (parsedUrl.protocol !== "https:" && !isLocalDevelopmentHttp) {
    throw new Error("The VMIS API must use HTTPS outside local development")
  }
  if (
    parsedUrl.pathname !== "/" ||
    parsedUrl.username ||
    parsedUrl.password ||
    parsedUrl.search ||
    parsedUrl.hash
  ) {
    throw new Error(
      "NEXT_PUBLIC_API_BASE_URL must be an origin without credentials or query parameters"
    )
  }

  return parsedUrl.toString().replace(/\/$/, "")
}

function getErrorMessage(payload: unknown, fallback: string): string {
  if (!payload || typeof payload !== "object") {
    return fallback
  }

  const errorPayload = payload as ApiErrorPayload
  if (typeof errorPayload.detail === "string") {
    return errorPayload.detail
  }
  if (typeof errorPayload.message === "string") {
    return errorPayload.message
  }
  if (Array.isArray(errorPayload.detail)) {
    const messages = errorPayload.detail
      .map((item) => {
        if (item && typeof item === "object" && "msg" in item) {
          return String(item.msg)
        }
        return null
      })
      .filter((message): message is string => message !== null)

    if (messages.length > 0) {
      return messages.join(" ")
    }
  }

  return fallback
}

export async function apiRequest<T>(
  path: string,
  init: RequestInit = {}
): Promise<T> {
  const requestUrl = `${getApiBaseUrl()}${path}`
  const headers = new Headers(init.headers)
  headers.set("Accept", "application/json")
  if (init.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json")
  }

  let response: Response
  try {
    response = await fetch(requestUrl, {
      ...init,
      headers,
      cache: "no-store",
      credentials: "include",
    })
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw error
    }
    throw new ApiError(
      "Unable to connect to the VMIS API. Check your connection and try again.",
      0
    )
  }

  const payload: unknown = await response.json().catch(() => null)
  if (!response.ok) {
    const fallback =
      response.statusText || "The request could not be completed."
    throw new ApiError(getErrorMessage(payload, fallback), response.status)
  }

  return payload as T
}
