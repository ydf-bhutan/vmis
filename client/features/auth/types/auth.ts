import type { ApiResponse } from "@/lib/api/types"

export type LoginCredentials = {
  email: string
  password: string
}

export type TokenData = {
  access_token: string
  token_type: "bearer"
  expires_in: number
}

export type TokenResponse = ApiResponse<TokenData>
