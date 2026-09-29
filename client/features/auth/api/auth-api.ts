import { apiRequest } from "@/lib/api/http"
import {
  clearAccessToken,
  setAccessToken,
} from "@/features/auth/lib/access-token"
import type {
  LoginCredentials,
  TokenResponse,
} from "@/features/auth/types/auth"
import type { ApiResponse } from "@/lib/api/types"

let refreshRequest: Promise<string> | null = null

export async function login(credentials: LoginCredentials): Promise<void> {
  const response = await apiRequest<TokenResponse>("/api/v1/auth/login", {
    method: "POST",
    body: JSON.stringify(credentials),
  })
  setAccessToken(response.data.access_token)
}

export function refreshAccessToken(): Promise<string> {
  if (!refreshRequest) {
    refreshRequest = apiRequest<TokenResponse>("/api/v1/auth/refresh", {
      method: "POST",
    })
      .then(({ data }) => {
        setAccessToken(data.access_token)
        return data.access_token
      })
      .catch((error: unknown) => {
        clearAccessToken()
        throw error
      })
      .finally(() => {
        refreshRequest = null
      })
  }

  return refreshRequest
}

export async function logout(): Promise<void> {
  try {
    await apiRequest<ApiResponse<null>>("/api/v1/auth/logout", {
      method: "POST",
    })
  } finally {
    clearAccessToken()
  }
}
