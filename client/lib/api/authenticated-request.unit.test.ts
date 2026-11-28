import { beforeEach, describe, expect, it, vi } from "vitest"
import { refreshAccessToken } from "@/features/auth/api/auth-api"
import {
  getAccessToken,
  setAccessToken,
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
  request.mockReset()
  refresh.mockReset().mockImplementation(async () => {
    setAccessToken("rotated-access")
    return "rotated-access"
  })
})

describe("authenticatedApiRequest", () => {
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
