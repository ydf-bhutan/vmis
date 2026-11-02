import { ApiError, apiRequest, getApiBaseUrl } from "@/lib/api/http"
import {
  clearAccessToken,
  getAccessToken,
} from "@/features/auth/lib/access-token"
import { refreshAccessToken } from "@/features/auth/api/auth-api"

export async function authenticatedApiRequest<T>(
  path: string,
  init: RequestInit = {}
): Promise<T> {
  function sendWithToken(token: string): Promise<T> {
    const headers = new Headers(init.headers)
    headers.set("Authorization", `Bearer ${token}`)
    return apiRequest<T>(path, { ...init, headers })
  }

  let accessToken = getAccessToken()
  if (!accessToken) accessToken = await refreshAccessToken()

  try {
    return await sendWithToken(accessToken)
  } catch (error) {
    if (!(error instanceof ApiError) || error.status !== 401) throw error
    clearAccessToken()
    accessToken = await refreshAccessToken()
    try {
      return await sendWithToken(accessToken)
    } catch (retryError) {
      if (retryError instanceof ApiError && retryError.status === 401)
        clearAccessToken()
      throw retryError
    }
  }
}

export async function authenticatedApiBlobRequest(
  path: string,
  init: RequestInit = {}
): Promise<Blob> {
  async function sendWithToken(token: string): Promise<Blob> {
    const headers = new Headers(init.headers)
    headers.set("Authorization", `Bearer ${token}`)
    if (!headers.has("Accept"))
      headers.set(
        "Accept",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
      )
    let response: Response
    try {
      response = await fetch(`${getApiBaseUrl()}${path}`, {
        ...init,
        headers,
        cache: "no-store",
        credentials: "include",
      })
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError")
        throw error
      throw new ApiError(
        "Unable to connect to the VMIS API. Check your connection and try again.",
        0
      )
    }
    if (!response.ok) {
      const payload: unknown = await response.json().catch(() => null)
      const detail =
        payload && typeof payload === "object" && "detail" in payload
          ? (payload as { detail?: unknown }).detail
          : null
      throw new ApiError(
        typeof detail === "string"
          ? detail
          : response.statusText || "The request could not be completed.",
        response.status
      )
    }
    return response.blob()
  }

  let accessToken = getAccessToken()
  if (!accessToken) accessToken = await refreshAccessToken()
  try {
    return await sendWithToken(accessToken)
  } catch (error) {
    if (!(error instanceof ApiError) || error.status !== 401) throw error
    clearAccessToken()
    accessToken = await refreshAccessToken()
    try {
      return await sendWithToken(accessToken)
    } catch (retryError) {
      if (retryError instanceof ApiError && retryError.status === 401)
        clearAccessToken()
      throw retryError
    }
  }
}
