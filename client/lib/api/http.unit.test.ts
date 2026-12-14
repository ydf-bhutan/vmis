import { afterEach, describe, expect, it, vi } from "vitest"
import { ApiError, apiRequest, getApiBaseUrl } from "./http"

afterEach(() => vi.unstubAllGlobals())

describe("API origin", () => {
  it.each([
    "http://api.example.test",
    "https://user:secret@api.example.test",
    "https://api.example.test/v1",
    "https://api.example.test?token=secret",
  ])("rejects an unsafe configured origin: %s", (origin) => {
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", origin)
    expect(() => getApiBaseUrl()).toThrow()
  })

  it("accepts an HTTPS origin and removes its trailing slash", () => {
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "https://api.example.test/")
    expect(getApiBaseUrl()).toBe("https://api.example.test")
  })
})

describe("apiRequest", () => {
  it("reads Retry-After and leaves retrying a rejected mutation to the caller", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      Response.json(
        { detail: "Too many requests" },
        {
          status: 429,
          headers: { "Retry-After": "7" },
        }
      )
    )
    vi.stubGlobal("fetch", fetchMock)
    await expect(
      apiRequest("/api/v1/auth/login", { method: "POST" })
    ).rejects.toMatchObject({
      status: 429,
      retryAfterSeconds: 7,
      message: "Too many attempts. Try again in 7 seconds.",
    })
    expect(fetchMock).toHaveBeenCalledOnce()
  })
  it("downloads binary exports without parsing them as JSON and preserves the requested media type", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(
        new Response("%PDF-1.7 synthetic export", { status: 200 })
      )
    vi.stubGlobal("fetch", fetchMock)
    const file = await apiRequest<Blob>(
      "/api/v1/events/example/report/export",
      { headers: { Accept: "application/pdf" } },
      "blob"
    )
    expect(await file.text()).toBe("%PDF-1.7 synthetic export")
    expect(new Headers(fetchMock.mock.calls[0][1].headers).get("accept")).toBe(
      "application/pdf"
    )
  })
  it("sends JSON requests with cookies and preserves caller headers", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(
        new Response(JSON.stringify({ data: { id: "saved" } }), { status: 201 })
      )
    vi.stubGlobal("fetch", fetchMock)

    await expect(
      apiRequest("/api/v1/items", {
        method: "POST",
        body: JSON.stringify({ name: "Example" }),
        headers: { "X-Request-ID": "request-1" },
      })
    ).resolves.toEqual({ data: { id: "saved" } })

    expect(fetchMock).toHaveBeenCalledOnce()
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit]
    expect(url).toBe("https://api.vmis.test/api/v1/items")
    expect(init).toMatchObject({
      method: "POST",
      credentials: "include",
      cache: "no-store",
    })
    const headers = new Headers(init.headers)
    expect(headers.get("accept")).toBe("application/json")
    expect(headers.get("content-type")).toBe("application/json")
    expect(headers.get("x-request-id")).toBe("request-1")
  })

  it("uses the server validation messages and HTTP status", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            detail: [{ msg: "Invalid name" }, { msg: "Invalid date" }],
          }),
          {
            status: 422,
          }
        )
      )
    )
    await expect(apiRequest("/api/v1/items")).rejects.toMatchObject({
      name: "ApiError",
      status: 422,
      message: "Invalid name Invalid date",
    })
  })

  it("preserves field locations without retaining rejected values or error context", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            detail: [
              {
                loc: ["body", "website_url"],
                msg: "Invalid link",
                input: "private-value",
                ctx: { error: "private-context" },
              },
            ],
          }),
          { status: 422 }
        )
      )
    )
    await expect(apiRequest("/api/v1/items")).rejects.toMatchObject({
      validationErrors: [{ loc: ["body", "website_url"], msg: "Invalid link" }],
    })
    try {
      await apiRequest("/api/v1/items")
    } catch (error) {
      expect(JSON.stringify(error)).not.toContain("private-value")
      expect(JSON.stringify(error)).not.toContain("private-context")
    }
  })

  it("turns network failures into a retryable API error", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("offline")))
    await expect(apiRequest("/api/v1/items")).rejects.toMatchObject({
      status: 0,
      message: expect.stringContaining("Check your connection"),
    })
  })

  it("preserves an aborted request", async () => {
    const aborted = new DOMException("Aborted", "AbortError")
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(aborted))
    await expect(apiRequest("/api/v1/items")).rejects.toBe(aborted)
  })

  it("exposes status on API errors", () => {
    expect(new ApiError("Forbidden", 403)).toMatchObject({
      name: "ApiError",
      status: 403,
      message: "Forbidden",
    })
  })
})
