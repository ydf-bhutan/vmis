import { ApiError, apiRequest } from "@/lib/api/http"
import {
  getAccessToken,
  getSessionRevision,
  updateSessionAccessToken,
} from "@/features/auth/lib/access-token"
import { refreshAccessToken } from "@/features/auth/api/auth-api"

export async function authenticatedApiRequest<T>(
  path: string,
  init: RequestInit = {},
  responseType: "json" | "blob" = "json"
): Promise<T> {
  const session = getSessionRevision()

  function checkRequest() {
    init.signal?.throwIfAborted()
    if (getSessionRevision() !== session)
      throw new ApiError("Your session changed. Sign in again.", 401)
  }

  async function sendWithToken(token: string): Promise<T> {
    checkRequest()
    const headers = new Headers(init.headers)
    headers.set("Authorization", `Bearer ${token}`)
    const result = await (responseType === "blob"
      ? apiRequest<T>(path, { ...init, headers }, "blob")
      : apiRequest<T>(path, { ...init, headers }))
    checkRequest()
    return result
  }

  checkRequest()
  let accessToken = getAccessToken()
  if (!accessToken) accessToken = await refreshAccessToken()

  try {
    return await sendWithToken(accessToken)
  } catch (error) {
    checkRequest()
    if (!(error instanceof ApiError) || error.status !== 401) throw error
    const currentToken = getAccessToken()
    accessToken =
      currentToken && currentToken !== accessToken
        ? currentToken
        : await refreshAccessToken()
    try {
      return await sendWithToken(accessToken)
    } catch (retryError) {
      checkRequest()
      if (
        retryError instanceof ApiError &&
        retryError.status === 401 &&
        getAccessToken() === accessToken
      )
        updateSessionAccessToken(session, null)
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
