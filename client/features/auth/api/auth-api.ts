import { apiRequest, ApiError, retryMessage } from "@/lib/api/http"
import {
  clearAccessToken,
  getSessionRevision,
  setAccessToken,
  updateSessionAccessToken,
} from "@/features/auth/lib/access-token"
import type {
  LoginCredentials,
  TokenResponse,
} from "@/features/auth/types/auth"
import type { ApiResponse } from "@/lib/api/types"
import type { Verification } from "@/features/registration/types/api"
import type { RegistrationOption } from "@/features/registration/data/registration-paths"
import type { GetTurnstileToken } from "@/features/auth/components/turnstile"

let refreshRequest: { revision: number; promise: Promise<string> } | null = null
let refreshBackoff: {
  revision: number
  until: number
  error: ApiError
} | null = null
let sessionChanges = 0

export type VerificationSession = {
  verificationRequired: true
  user_id: string
  email: string
  verification_token: string
  challenge?: Verification | null
  registration_intent?: RegistrationOption
}

export type AuthenticatorChallenge = {
  verificationRequired?: false
  challengeToken: string
}

let verificationResume: Promise<VerificationSession | null> | null = null
export function resumeVerification(): Promise<VerificationSession | null> {
  if (!verificationResume) {
    verificationResume = apiRequest<
      ApiResponse<Omit<VerificationSession, "verificationRequired"> | null>
    >("/api/v1/auth/email-verification/resume", { method: "POST" })
      .then(({ data }) =>
        data ? { ...data, verificationRequired: true as const } : null
      )
      .finally(() => {
        verificationResume = null
      })
  }
  return verificationResume
}

export async function cancelVerification(): Promise<void> {
  await apiRequest("/api/v1/auth/email-verification/session", {
    method: "DELETE",
  })
}

export async function login(
  credentials: LoginCredentials,
  registrationIntent: RegistrationOption = "volunteer",
  getTurnstileToken?: GetTurnstileToken
): Promise<void | VerificationSession | AuthenticatorChallenge> {
  clearAccessToken()
  const revision = getSessionRevision()
  sessionChanges += 1
  try {
    const token = await getTurnstileToken?.("login")
    // Let an earlier refresh response finish writing its cookie before login.
    await refreshRequest?.promise.catch(() => undefined)
    const response = await apiRequest<
      TokenResponse | ApiResponse<{ challenge_token: string }>
    >("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify(credentials),
      ...(token ? { headers: { "X-Turnstile-Token": token } } : {}),
    })
    if (getSessionRevision() !== revision)
      throw new ApiError("Your session changed. Sign in again.", 401)
    if ("challenge_token" in response.data)
      return { challengeToken: response.data.challenge_token }
    setAccessToken(response.data.access_token)
  } catch (error) {
    if (
      error instanceof ApiError &&
      error.code === "EMAIL_VERIFICATION_REQUIRED"
    ) {
      const token = await getTurnstileToken?.("verification_session")
      const response = await apiRequest<
        ApiResponse<Omit<VerificationSession, "verificationRequired">>
      >("/api/v1/auth/email-verification/session", {
        method: "POST",
        ...(token ? { headers: { "X-Turnstile-Token": token } } : {}),
        body: JSON.stringify({
          ...credentials,
          registration_intent: registrationIntent,
        }),
      })
      if (getSessionRevision() !== revision)
        throw new ApiError("Your session changed. Sign in again.", 401)
      return { ...response.data, verificationRequired: true }
    }
    throw error
  } finally {
    sessionChanges -= 1
  }
}

export function refreshAccessToken(): Promise<string> {
  if (sessionChanges)
    return Promise.reject(
      new ApiError("Your session is changing. Sign in again.", 401)
    )
  const revision = getSessionRevision()
  if (
    refreshBackoff?.revision === revision &&
    refreshBackoff.until > Date.now()
  ) {
    const error = refreshBackoff.error
    if (!error.retryAfterSeconds) return Promise.reject(error)
    const seconds = Math.ceil((refreshBackoff.until - Date.now()) / 1000)
    return Promise.reject(
      new ApiError(
        retryMessage(error.message, seconds),
        429,
        error.code,
        [],
        seconds
      )
    )
  }
  refreshBackoff = null
  if (!refreshRequest || refreshRequest.revision !== revision) {
    const promise = apiRequest<TokenResponse>("/api/v1/auth/refresh", {
      method: "POST",
    })
      .then(({ data }) => {
        if (getSessionRevision() !== revision)
          throw new ApiError("Your session changed. Sign in again.", 401)
        updateSessionAccessToken(revision, data.access_token)
        return data.access_token
      })
      .catch((error: unknown) => {
        updateSessionAccessToken(revision, null)
        if (
          getSessionRevision() === revision &&
          error instanceof ApiError &&
          (error.status === 429 || error.status === 503)
        ) {
          refreshBackoff = {
            revision,
            until: Date.now() + (error.retryAfterSeconds ?? 2) * 1000,
            error,
          }
        }
        throw error
      })
      .finally(() => {
        if (refreshRequest?.revision === revision) refreshRequest = null
      })
    refreshRequest = { revision, promise }
  }

  return refreshRequest.promise
}

export async function logout(): Promise<void> {
  clearAccessToken()
  sessionChanges += 1
  try {
    await refreshRequest?.promise.catch(() => undefined)
    await apiRequest<ApiResponse<null>>("/api/v1/auth/logout", {
      method: "POST",
    })
  } finally {
    sessionChanges -= 1
  }
}

export async function completeAuthenticatorLogin(
  challengeToken: string,
  code: string
) {
  const revision = getSessionRevision()
  sessionChanges += 1
  try {
    await refreshRequest?.promise.catch(() => undefined)
    const response = await apiRequest<TokenResponse>("/api/v1/auth/mfa/login", {
      method: "POST",
      body: JSON.stringify({ challenge_token: challengeToken, code }),
    })
    if (getSessionRevision() !== revision)
      throw new ApiError("Your session changed. Sign in again.", 401)
    setAccessToken(response.data.access_token)
  } finally {
    sessionChanges -= 1
  }
}
