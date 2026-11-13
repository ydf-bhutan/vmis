import { beforeEach, describe, expect, it, vi } from "vitest"
import {
  getProfile,
  listProfiles,
  listPublicCoordinators,
  profileAction,
  saveProfile,
  safePortraitUrl,
} from "./directory-api"
import { portraitError } from "./portrait-upload"

const mocks = vi.hoisted(() => ({
  privateRequest: vi.fn(),
  publicRequest: vi.fn(),
}))
vi.mock("@/lib/api/authenticated-request", () => ({
  authenticatedApiRequest: mocks.privateRequest,
}))
vi.mock("@/lib/api/http", () => ({ apiRequest: mocks.publicRequest }))
beforeEach(() => {
  vi.clearAllMocks()
  mocks.privateRequest.mockResolvedValue({ data: { version: 4 } })
  mocks.publicRequest.mockResolvedValue({ data: [], meta: { total_items: 0 } })
})
describe("public coordinator API", () => {
  it("keeps owner and admin reads on separate authenticated routes", async () => {
    await getProfile()
    await getProfile("person-1")
    expect(mocks.privateRequest.mock.calls.map((call) => call[0])).toEqual([
      "/api/v1/me/public-coordinator-profile",
      "/api/v1/admin/public-coordinators/person-1",
    ])
  })
  it("sends pagination and filters to the server", async () => {
    const filters = new URLSearchParams({
      page: "3",
      page_size: "20",
      visibility: "PUBLISHED",
    })
    await listProfiles(filters)
    expect(mocks.privateRequest.mock.calls[0][0]).toContain(
      "page=3&page_size=20&visibility=PUBLISHED"
    )
  })
  it("loads public data without the authenticated request helper", async () => {
    await listPublicCoordinators(new URLSearchParams({ page: "2" }))
    expect(mocks.publicRequest).toHaveBeenCalledWith(
      "/api/v1/public/coordinators?page=2",
      expect.objectContaining({ cache: "no-store" })
    )
    expect(mocks.privateRequest).not.toHaveBeenCalled()
  })
  it("saves only public content and an optimistic version", async () => {
    const data = {
      version: 3,
      introduction: "Introduction",
      quote: null,
      portrait_file_id: null,
    }
    await saveProfile(data)
    expect(JSON.parse(mocks.privateRequest.mock.calls[0][1].body)).toEqual(data)
  })
  it("routes review decisions to admin review with feedback and version", async () => {
    await profileAction("person-1", 4, "request-changes", "Please revise")
    expect(mocks.privateRequest.mock.calls[0][0]).toBe(
      "/api/v1/admin/public-coordinators/person-1/review"
    )
    expect(JSON.parse(mocks.privateRequest.mock.calls[0][1].body)).toEqual({
      version: 4,
      action: "request-changes",
      feedback: "Please revise",
    })
  })
  it("hides through the owner endpoint without publication fields", async () => {
    await profileAction(undefined, 5, "hide")
    expect(mocks.privateRequest.mock.calls[0][0]).toBe(
      "/api/v1/me/public-coordinator-profile/hide"
    )
    expect(JSON.parse(mocks.privateRequest.mock.calls[0][1].body)).toEqual({
      version: 5,
    })
  })
  it.each([
    "javascript:alert(1)",
    "data:image/png;base64,AA",
    "https://user:password@example.com/a",
    "http://example.com/a",
  ])("rejects unsafe portrait addresses: %s", (url) => {
    expect(() => safePortraitUrl(url)).toThrow()
  })
  it("accepts verified storage HTTPS addresses", () =>
    expect(safePortraitUrl("https://storage.test/portrait.png")).toBe(
      "https://storage.test/portrait.png"
    ))
  it("validates portrait size and image type before uploading", () => {
    expect(
      portraitError(new File(["x"], "photo.png", { type: "image/png" }))
    ).toBeNull()
    expect(
      portraitError(new File([], "photo.png", { type: "image/png" }))
    ).toMatch(/5 MB/)
    expect(
      portraitError(
        new File(["x"], "document.pdf", { type: "application/pdf" })
      )
    ).toMatch(/JPEG or PNG/)
  })
})
