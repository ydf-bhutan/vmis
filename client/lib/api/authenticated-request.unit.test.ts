import { beforeEach, describe, expect, it, vi } from "vitest"
import { refreshAccessToken } from "@/features/auth/api/auth-api"
import {
  clearAccessToken,
  getAccessToken,
  setAccessToken,
  getSessionRevision,
  updateSessionAccessToken,
} from "@/features/auth/lib/access-token"
import { ApiError, apiRequest } from "./http"
import {
  authenticatedApiRequest,
  authenticatedApiBlobRequest,
} from "./authenticated-request"

vi.mock("./http", async (importOriginal) => ({
  ...(await importOriginal<typeof import("./http")>()),
  apiRequest: vi.fn(),
}))
vi.mock("@/features/auth/api/auth-api", () => ({ refreshAccessToken: vi.fn() }))
const request = vi.mocked(apiRequest)
const refresh = vi.mocked(refreshAccessToken)

beforeEach(() => {
  clearAccessToken()
  request.mockReset()
  refresh.mockReset().mockImplementation(async () => {
    updateSessionAccessToken(getSessionRevision(), "rotated-access")
    return "rotated-access"
  })
})

describe("authenticatedApiRequest", () => {
  it("waits for a short rate limit and resends the request", async () => {
    vi.useFakeTimers()
    try {
      setAccessToken("current-access")
      request
        .mockRejectedValueOnce(new ApiError("Limited", 429, undefined, [], 1))
        .mockResolvedValueOnce({ data: "saved" })
      const result = authenticatedApiRequest("/private", { method: "POST" })
      await vi.advanceTimersByTimeAsync(999)
      expect(request).toHaveBeenCalledOnce()
      await vi.advanceTimersByTimeAsync(1)
      await expect(result).resolves.toEqual({ data: "saved" })
      expect(request).toHaveBeenCalledTimes(2)
    } finally {
      vi.useRealTimers()
    }
  })
  it.each([undefined, 60])(
    "reports a rate limit with a wait of %s seconds immediately",
    async (seconds) => {
      setAccessToken("current-access")
      const limited = new ApiError("Limited", 429, undefined, [], seconds)
      request.mockRejectedValue(limited)
      await expect(authenticatedApiRequest("/private")).rejects.toBe(limited)
      expect(request).toHaveBeenCalledOnce()
    }
  )
  it("stops after three waits", async () => {
    vi.useFakeTimers()
    try {
      setAccessToken("current-access")
      const limited = new ApiError("Limited", 429, undefined, [], 1)
      request.mockRejectedValue(limited)
      const rejected = expect(authenticatedApiRequest("/private")).rejects.toBe(
        limited
      )
      await vi.advanceTimersByTimeAsync(3000)
      await rejected
      expect(request).toHaveBeenCalledTimes(4)
    } finally {
      vi.useRealTimers()
    }
  })
  it("cancels while waiting without resending", async () => {
    setAccessToken("current-access")
    request.mockRejectedValue(new ApiError("Limited", 429, undefined, [], 5))
    const controller = new AbortController()
    const rejected = expect(
      authenticatedApiRequest("/private", { signal: controller.signal })
    ).rejects.toMatchObject({ name: "AbortError" })
    await vi.waitFor(() => expect(request).toHaveBeenCalledOnce())
    controller.abort()
    await rejected
    expect(request).toHaveBeenCalledOnce()
  })
  it("refreshes an expired export request using the same authenticated transport", async () => {
    setAccessToken("expired-access")
    const file = new Blob(["synthetic export"])
    request
      .mockRejectedValueOnce(new ApiError("Expired", 401))
      .mockResolvedValueOnce(file)
    await expect(
      authenticatedApiBlobRequest("/export", {
        headers: { Accept: "application/pdf" },
      })
    ).resolves.toBe(file)
    expect(refresh).toHaveBeenCalledOnce()
    expect(request.mock.calls[1][2]).toBe("blob")
    const headers = new Headers(request.mock.calls[1][1]?.headers)
    expect(headers.get("authorization")).toBe("Bearer rotated-access")
    expect(headers.get("accept")).toBe("application/pdf")
  })
  it("uses the memory token, preserves options, and replaces caller authorization", async () => {
    setAccessToken("current-access")
    request.mockResolvedValue({ data: "saved" })
    const signal = new AbortController().signal
    await expect(
      authenticatedApiRequest("/private", {
        method: "POST",
        body: "{}",
        signal,
        headers: { Authorization: "untrusted", "X-Request-ID": "test-request" },
      })
    ).resolves.toEqual({ data: "saved" })
    expect(request).toHaveBeenCalledWith("/private", {
      method: "POST",
      body: "{}",
      signal,
      headers: expect.any(Headers),
    })
    const headers = new Headers(request.mock.calls[0][1]?.headers)
    expect(headers.get("authorization")).toBe("Bearer current-access")
    expect(headers.get("x-request-id")).toBe("test-request")
    expect(
      Array.from(headers.keys()).filter((name) => name === "authorization")
    ).toHaveLength(1)
    expect(refresh).not.toHaveBeenCalled()
  })

  it("refreshes before a private request when memory credentials are absent", async () => {
    request.mockResolvedValue({ data: "private" })
    await authenticatedApiRequest("/private")
    expect(refresh).toHaveBeenCalledOnce()
    expect(
      new Headers(request.mock.calls[0][1]?.headers).get("authorization")
    ).toBe("Bearer rotated-access")
  })

  it("retries once with rotated credentials after a 401", async () => {
    setAccessToken("expired-access")
    request
      .mockRejectedValueOnce(new ApiError("Expired", 401))
      .mockResolvedValueOnce({ data: "private" })
    await expect(authenticatedApiRequest("/private")).resolves.toEqual({
      data: "private",
    })
    expect(request).toHaveBeenCalledTimes(2)
    expect(refresh).toHaveBeenCalledOnce()
    expect(
      new Headers(request.mock.calls[1][1]?.headers).get("authorization")
    ).toBe("Bearer rotated-access")
  })

  it("stops after a second 401 and removes the rejected token", async () => {
    setAccessToken("expired-access")
    request.mockRejectedValue(new ApiError("Unauthorized", 401))
    await expect(authenticatedApiRequest("/private")).rejects.toMatchObject({
      status: 401,
    })
    expect(request).toHaveBeenCalledTimes(2)
    expect(refresh).toHaveBeenCalledOnce()
    expect(getAccessToken()).toBeNull()
  })

  it("uses the rotated token when an older 401 arrives after refresh", async () => {
    setAccessToken("expired-access")
    const older = Promise.withResolvers<never>()
    request
      .mockReturnValueOnce(older.promise)
      .mockRejectedValueOnce(new ApiError("Expired", 401))
      .mockResolvedValue({ data: "private" })
    const first = authenticatedApiRequest("/first")
    await authenticatedApiRequest("/second")
    older.reject(new ApiError("Expired", 401))
    await expect(first).resolves.toEqual({ data: "private" })
    expect(refresh).toHaveBeenCalledOnce()
    expect(getAccessToken()).toBe("rotated-access")
  })

  it.each([200, 401])(
    "discards a previous account's HTTP %s response after sign-out and sign-in",
    async (status) => {
      setAccessToken("previous-session")
      const older = Promise.withResolvers<object>()
      request.mockReturnValueOnce(older.promise)
      const pending = authenticatedApiRequest("/private", { method: "POST" })
      clearAccessToken()
      setAccessToken("new-session")
      if (status === 200) older.resolve({ data: "previous account" })
      else older.reject(new ApiError("Expired", 401))
      await expect(pending).rejects.toMatchObject({ status: 401 })
      expect(request).toHaveBeenCalledOnce()
      expect(refresh).not.toHaveBeenCalled()
      expect(getAccessToken()).toBe("new-session")
    }
  )

  it("stops an aborted request before dispatch after shared session restoration", async () => {
    const controller = new AbortController()
    const restored = Promise.withResolvers<string>()
    refresh.mockReturnValueOnce(restored.promise)
    const pending = authenticatedApiRequest("/private", {
      signal: controller.signal,
    })
    controller.abort()
    restored.resolve("rotated-access")
    await expect(pending).rejects.toMatchObject({ name: "AbortError" })
    expect(request).not.toHaveBeenCalled()
  })

  it.each([403, 409, 503])("does not refresh after HTTP %s", async (status) => {
    setAccessToken("current-access")
    const error = new ApiError("Request failed", status)
    request.mockRejectedValue(error)
    await expect(authenticatedApiRequest("/private")).rejects.toBe(error)
    expect(request).toHaveBeenCalledOnce()
    expect(refresh).not.toHaveBeenCalled()
  })

  it("does not send the request when restoring the session fails", async () => {
    refresh.mockRejectedValue(new ApiError("Missing refresh cookie", 401))
    await expect(authenticatedApiRequest("/private")).rejects.toMatchObject({
      status: 401,
    })
    expect(request).not.toHaveBeenCalled()
  })
})
