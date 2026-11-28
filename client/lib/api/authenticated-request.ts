import { ApiError, apiRequest } from "@/lib/api/http"
import {
  clearAccessToken,
  getAccessToken,
} from "@/features/auth/lib/access-token"
import { refreshAccessToken } from "@/features/auth/api/auth-api"

export async function authenticatedApiRequest<T>(
  path: string,
  init: RequestInit = {},
  responseType: "json" | "blob" = "json"
): Promise<T> {
  function sendWithToken(token: string): Promise<T> {
    const headers = new Headers(init.headers)
    headers.set("Authorization", `Bearer ${token}`)
    return responseType === "blob"
      ? apiRequest<T>(path, { ...init, headers }, "blob")
      : apiRequest<T>(path, { ...init, headers })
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

export function authenticatedApiBlobRequest(
  path: string,
  init: RequestInit = {}
): Promise<Blob> {
  return authenticatedApiRequest<Blob>(path, init, "blob")
}
