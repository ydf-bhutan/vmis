import { ApiError, apiRequest } from "@/lib/api/http"
import { clearAccessToken, getAccessToken } from "@/features/auth/lib/access-token"
import { refreshAccessToken } from "@/features/auth/api/auth-api"

export async function authenticatedApiRequest<T>(path: string, init: RequestInit = {}): Promise<T> {
  let accessToken = getAccessToken()
  if (!accessToken) accessToken = await refreshAccessToken()

  try {
    return await apiRequest<T>(path, {
      ...init,
      headers: { ...Object.fromEntries(new Headers(init.headers)), Authorization: `Bearer ${accessToken}` },
    })
  } catch (error) {
    if (!(error instanceof ApiError) || error.status !== 401) throw error
    clearAccessToken()
    accessToken = await refreshAccessToken()
    try {
      return await apiRequest<T>(path, {
        ...init,
        headers: { ...Object.fromEntries(new Headers(init.headers)), Authorization: `Bearer ${accessToken}` },
      })
    } catch (retryError) {
      if (retryError instanceof ApiError && retryError.status === 401) clearAccessToken()
      throw retryError
    }
  }
}
