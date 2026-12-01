import { beforeEach, describe, expect, it, vi } from "vitest"
import {
  changeMembers,
  createShortlist,
  deleteShortlist,
  listCandidates,
  setShortlistStatus,
  updateShortlist,
} from "./shortlists-api"
const mock = vi.hoisted(() => vi.fn())
vi.mock("@/lib/api/authenticated-request", () => ({
  authenticatedApiRequest: mock,
}))
beforeEach(() => {
  vi.clearAllMocks()
  mock.mockResolvedValue({ data: { id: "list-1", version: 2 } })
})
describe("shortlist API", () => {
  it("creates using only name and purpose", async () => {
    await createShortlist({ name: "Outreach", purpose: "Community" })
    expect(mock.mock.calls[0][0]).toBe("/api/v1/volunteer-shortlists")
    expect(JSON.parse(mock.mock.calls[0][1].body)).toEqual({
      name: "Outreach",
      purpose: "Community",
    })
  })
  it("updates with optimistic concurrency version", async () => {
    await updateShortlist("list-1", {
      name: "Updated",
      purpose: "",
      version: 2,
    })
    expect(mock.mock.calls[0][1].method).toBe("PUT")
    expect(JSON.parse(mock.mock.calls[0][1].body).version).toBe(2)
  })
  it("sends server-side search, membership filters and pagination", async () => {
    await listCandidates(
      "list-1",
      new URLSearchParams({ view: "shortlisted", page: "2", search: "Sonam" })
    )
    expect(mock.mock.calls[0][0]).toBe(
      "/api/v1/volunteer-shortlists/list-1/volunteers?view=shortlisted&page=2&search=Sonam"
    )
  })
  it("adds and removes memberships rather than changing volunteer profiles", async () => {
    await changeMembers("list-1", 3, ["a", "b"], "add")
    expect(mock.mock.calls[0][0]).toBe(
      "/api/v1/volunteer-shortlists/list-1/volunteers/add"
    )
    expect(JSON.parse(mock.mock.calls[0][1].body)).toEqual({
      version: 3,
      volunteer_ids: ["a", "b"],
    })
  })
  it("archives through an explicit action with the current version", async () => {
    await setShortlistStatus("list-1", 4, "archive")
    expect(mock.mock.calls[0][0]).toBe(
      "/api/v1/volunteer-shortlists/list-1/archive"
    )
    expect(JSON.parse(mock.mock.calls[0][1].body)).toEqual({ version: 4 })
  })
  it("deletes a versioned shortlist in the selected workspace", async () => {
    await deleteShortlist("list-1", 4, "coordinator")
    expect(mock.mock.calls[0][0]).toBe(
      "/api/v1/volunteer-shortlists/list-1?kind=coordinator"
    )
    expect(mock.mock.calls[0][1].method).toBe("DELETE")
    expect(JSON.parse(mock.mock.calls[0][1].body)).toEqual({ version: 4 })
  })
})
