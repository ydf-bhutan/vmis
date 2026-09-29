import { apiRequest, ApiError } from "@/lib/api/http"
import {
  clearAccessToken,
  getAccessToken,
} from "@/features/auth/lib/access-token"
import { refreshAccessToken } from "@/features/auth/api/auth-api"
import type { User } from "@/features/users/types/user"
import type { ApiResponse } from "@/lib/api/types"

async function requestCurrentUser(accessToken: string): Promise<User> {
  const response = await apiRequest<ApiResponse<User>>("/api/v1/auth/me", {
    headers: { Authorization: `Bearer ${accessToken}` },
  })
  return response.data
}

export async function getCurrentUser(): Promise<User> {
  let accessToken = getAccessToken()
  if (!accessToken) {
    accessToken = await refreshAccessToken()
  }

  try {
    return await requestCurrentUser(accessToken)
  } catch (error) {
    if (!(error instanceof ApiError) || error.status !== 401) {
      throw error
    }

    clearAccessToken()
    const refreshedAccessToken = await refreshAccessToken()

    try {
      return await requestCurrentUser(refreshedAccessToken)
    } catch (retryError) {
      if (retryError instanceof ApiError && retryError.status === 401) {
        clearAccessToken()
      }
      throw retryError
    }
  }
}
