import { ApiError, apiRequest } from "@/lib/api/http"
import {
  getAccessToken,
  getSessionRevision,
  updateSessionAccessToken,
} from "@/features/auth/lib/access-token"
import { refreshAccessToken } from "@/features/auth/api/auth-api"

const MAX_LIMIT_WAITS = 3
const MAX_LIMIT_WAIT_SECONDS = 5

function wait(seconds: number, signal?: AbortSignal | null): Promise<void> {
  return new Promise((resolve, reject) => {
    const abort = () => {
      clearTimeout(timer)
      reject(signal?.reason)
    }
    const timer = setTimeout(() => {
      signal?.removeEventListener("abort", abort)
      resolve()
    }, seconds * 1000)
    signal?.addEventListener("abort", abort, { once: true })
  })
}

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
    for (let waits = 0; ; waits += 1) {
      try {
        const result = await (responseType === "blob"
          ? apiRequest<T>(path, { ...init, headers }, "blob")
          : apiRequest<T>(path, { ...init, headers }))
        checkRequest()
        return result
      } catch (error) {
        // A 429 was refused before it was processed, so resending is safe. Short
        // waits let bulk actions and uploads finish; longer ones reach the user.
        const seconds =
          error instanceof ApiError && error.status === 429
            ? error.retryAfterSeconds
            : undefined
        if (
          !seconds ||
          seconds > MAX_LIMIT_WAIT_SECONDS ||
          waits >= MAX_LIMIT_WAITS
        )
          throw error
        await wait(seconds, init.signal)
        checkRequest()
      }
    }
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
