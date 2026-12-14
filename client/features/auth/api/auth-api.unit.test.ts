import { beforeEach, describe, expect, it, vi } from "vitest"
import { apiRequest, ApiError } from "@/lib/api/http"
import {
  clearAccessToken,
  getAccessToken,
  setAccessToken,
} from "../lib/access-token"
import {
  completeAuthenticatorLogin,
  login,
  logout,
  refreshAccessToken,
} from "./auth-api"

vi.mock("@/lib/api/http", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api/http")>()),
  apiRequest: vi.fn(),
}))
const request = vi.mocked(apiRequest)
const tokenResponse = (token: string) => ({
  success: true,
  data: { access_token: token, token_type: "bearer", expires_in: 900 },
})
beforeEach(() => {
  request.mockReset()
})

describe("auth API functions", () => {
  it("sends login credentials and keeps the returned access token in memory", async () => {
    request.mockResolvedValue(tokenResponse("synthetic-access"))
    await login({ email: "person@example.com", password: " secret password " })
    expect(request).toHaveBeenCalledWith("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify({
        email: "person@example.com",
        password: " secret password ",
      }),
    })
    expect(getAccessToken()).toBe("synthetic-access")
    expect(localStorage.length).toBe(0)
    expect(sessionStorage.length).toBe(0)
  })

  it("stores an access token only after authenticator verification", async () => {
    request.mockResolvedValueOnce({
      data: { challenge_token: "synthetic-challenge" },
    })
    await expect(
      login({ email: "person@example.com", password: "password" })
    ).resolves.toEqual({ challengeToken: "synthetic-challenge" })
    expect(getAccessToken()).toBeNull()
    request.mockResolvedValueOnce(tokenResponse("verified-access"))
    await completeAuthenticatorLogin("synthetic-challenge", "123456")
    expect(request).toHaveBeenLastCalledWith("/api/v1/auth/mfa/login", {
      method: "POST",
      body: JSON.stringify({
        challenge_token: "synthetic-challenge",
        code: "123456",
      }),
    })
    expect(getAccessToken()).toBe("verified-access")
  })

  it("propagates rejected login without setting a token", async () => {
    const error = new Error("Invalid credentials")
    request.mockRejectedValue(error)
    await expect(
      login({ email: "person@example.com", password: "wrong" })
    ).rejects.toBe(error)
    expect(getAccessToken()).toBeNull()
  })

  it("uses a fresh Turnstile token for a password-based verification session", async () => {
    request
      .mockRejectedValueOnce(
        new ApiError("Verify email", 403, "EMAIL_VERIFICATION_REQUIRED")
      )
      .mockResolvedValueOnce({ data: { email: "person@example.com" } })
    const getToken = vi
      .fn()
      .mockResolvedValueOnce("login-proof")
      .mockResolvedValueOnce("verification-proof")
    await expect(
      login(
        { email: "person@example.com", password: "password" },
        "volunteer",
        getToken
      )
    ).resolves.toMatchObject({ verificationRequired: true })
    expect(getToken.mock.calls).toEqual([["login"], ["verification_session"]])
    expect(request).toHaveBeenNthCalledWith(
      1,
      "/api/v1/auth/login",
      expect.objectContaining({
        headers: { "X-Turnstile-Token": "login-proof" },
      })
    )
    expect(request).toHaveBeenNthCalledWith(
      2,
      "/api/v1/auth/email-verification/session",
      expect.objectContaining({
        headers: { "X-Turnstile-Token": "verification-proof" },
      })
    )
  })

  it("coalesces simultaneous refresh requests and permits the next rotation", async () => {
    let resolve!: (value: ReturnType<typeof tokenResponse>) => void
    request.mockReturnValueOnce(
      new Promise((done) => {
        resolve = done
      })
    )
    const first = refreshAccessToken()
    const second = refreshAccessToken()
    expect(first).toBe(second)
    expect(request).toHaveBeenCalledOnce()
    resolve(tokenResponse("rotated-access"))
    await expect(first).resolves.toBe("rotated-access")
    expect(getAccessToken()).toBe("rotated-access")
    request.mockResolvedValueOnce(tokenResponse("next-access"))
    await expect(refreshAccessToken()).resolves.toBe("next-access")
    expect(request).toHaveBeenCalledTimes(2)
    expect(request).toHaveBeenLastCalledWith("/api/v1/auth/refresh", {
      method: "POST",
    })
  })

  it("clears a stale token after refresh failure and allows recovery", async () => {
    setAccessToken("stale-access")
    const error = new Error("Refresh expired")
    request.mockRejectedValueOnce(error)
    await expect(refreshAccessToken()).rejects.toBe(error)
    expect(getAccessToken()).toBeNull()
    request.mockResolvedValueOnce(tokenResponse("recovered-access"))
    await expect(refreshAccessToken()).resolves.toBe("recovered-access")
  })

  it.each([429, 503])(
    "backs off repeated refresh calls after HTTP %s",
    async (status) => {
      clearAccessToken()
      vi.useFakeTimers()
      try {
        const error = new ApiError(
          "Refresh temporarily unavailable",
          status,
          undefined,
          [],
          status === 429 ? 5 : undefined
        )
        request.mockRejectedValueOnce(error)
        await expect(refreshAccessToken()).rejects.toBe(error)
        await expect(refreshAccessToken()).rejects.toMatchObject({ status })
        expect(request).toHaveBeenCalledOnce()
        vi.advanceTimersByTime(5000)
        request.mockResolvedValueOnce(tokenResponse("access-after-backoff"))
        await expect(refreshAccessToken()).resolves.toBe("access-after-backoff")
      } finally {
        vi.useRealTimers()
      }
    }
  )

  it("finishes a pending cookie rotation before sending logout", async () => {
    const rotation = Promise.withResolvers<ReturnType<typeof tokenResponse>>()
    request.mockReturnValueOnce(rotation.promise)
    request.mockResolvedValueOnce({ success: true, data: null })
    const refresh = refreshAccessToken()
    const discarded = expect(refresh).rejects.toMatchObject({ status: 401 })
    const signedOut = logout()
    expect(request).toHaveBeenCalledOnce()
    expect(getAccessToken()).toBeNull()
    rotation.resolve(tokenResponse("previous-session"))
    await discarded
    await signedOut
    expect(request).toHaveBeenNthCalledWith(2, "/api/v1/auth/logout", {
      method: "POST",
    })
    expect(getAccessToken()).toBeNull()
  })

  it.each([false, true])(
    "clears access credentials on logout (request failure: %s)",
    async (fails) => {
      setAccessToken("synthetic-access")
      if (fails) request.mockRejectedValueOnce(new Error("Network unavailable"))
      else request.mockResolvedValueOnce({ success: true, data: null })
      if (fails) await expect(logout()).rejects.toThrow("Network unavailable")
      else await logout()
      expect(getAccessToken()).toBeNull()
      expect(request).toHaveBeenCalledWith("/api/v1/auth/logout", {
        method: "POST",
      })
    }
  )

  it("clears the in-memory token without persisting it", () => {
    setAccessToken("synthetic-access")
    clearAccessToken()
    expect(getAccessToken()).toBeNull()
    expect(localStorage.length).toBe(0)
    expect(sessionStorage.length).toBe(0)
  })
})
