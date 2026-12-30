import { beforeEach, describe, expect, it, vi } from "vitest"
import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import {
  dismiss,
  inbox,
  markRead,
  readAll,
  safeActionPath,
} from "./notifications-api"

vi.mock("@/lib/api/authenticated-request", () => ({
  authenticatedApiRequest: vi.fn(),
}))
const request = vi.mocked(authenticatedApiRequest)

beforeEach(() => request.mockReset())

describe("notification actions", () => {
  it("accepts local paths and rejects external or ambiguous paths", () => {
    expect(safeActionPath("/dashboard/notifications")).toBe(
      "/dashboard/notifications"
    )
    expect(safeActionPath("https://other.example.test/")).toBeNull()
    expect(safeActionPath("//other.example.test/")).toBeNull()
    expect(safeActionPath("/\\other.example.test/")).toBeNull()
    expect(safeActionPath(null)).toBeNull()
  })

  it("passes cursor and unread filtering to the inbox request", async () => {
    await inbox("cursor+/=", true, 10)
    const [url] = request.mock.calls[0]
    expect(url.split("?")[0]).toBe("/api/v1/me/notifications")
    const params = new URLSearchParams(url.split("?")[1])
    expect(params.get("limit")).toBe("10")
    expect(params.get("unread_only")).toBe("true")
    expect(params.get("cursor")).toBe("cursor+/=")
  })

  it("marks everything read only up to the newest item shown", async () => {
    await readAll("2026-10-20T10:00:00.123456Z")
    expect(request).toHaveBeenCalledWith("/api/v1/me/notifications/read-all", {
      method: "POST",
      body: JSON.stringify({ up_to: "2026-10-20T10:00:00.123456Z" }),
    })
  })

  it("encodes notification IDs in mutation URLs", async () => {
    await markRead("a/b", false)
    expect(request).toHaveBeenCalledWith(
      "/api/v1/me/notifications/a%2Fb/read",
      { method: "PATCH", body: JSON.stringify({ is_read: false }) }
    )
    await dismiss("a/b")
    expect(request).toHaveBeenLastCalledWith("/api/v1/me/notifications/a%2Fb", {
      method: "DELETE",
    })
  })
})
