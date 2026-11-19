import { describe, expect, it, vi } from "vitest"
import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import { getReportRows, getReportsOverview, transitionReport } from "./api"

vi.mock("@/lib/api/authenticated-request", () => ({
  authenticatedApiRequest: vi.fn(),
}))

const request = vi.mocked(authenticatedApiRequest)

describe("reports API", () => {
  it("omits empty filters and preserves combined filters", async () => {
    request.mockResolvedValueOnce({ data: { metrics: [] } } as never)
    await getReportsOverview({
      period: "monthly",
      date_from: "2026-01-01",
      date_to: "",
      organization_id: "org-id",
      dzongkhag_id: "",
      event_type_id: "",
      event_status: "",
    })
    expect(request).toHaveBeenCalledWith(
      "/api/v1/admin/reports/overview?period=monthly&date_from=2026-01-01&organization_id=org-id",
      { signal: undefined }
    )
  })

  it("requests server-side pagination, search, and sorting", async () => {
    request.mockResolvedValueOnce({ data: [], meta: {} } as never)
    await getReportRows("events", 3, 50, "youth camp", "desc", {
      period: "monthly",
      date_from: "",
      date_to: "",
      organization_id: "",
      dzongkhag_id: "",
      event_type_id: "",
      event_status: "",
    })
    expect(request).toHaveBeenCalledWith(
      "/api/v1/admin/reports/events?page=3&page_size=50&search=youth+camp&sort_order=desc&period=monthly",
      { signal: undefined }
    )
  })

  it("sends an explicit workflow transition and return reason", async () => {
    request.mockResolvedValueOnce({ data: {} } as never)
    await transitionReport("report/id", "RETURN", "Add the outcome evidence")
    expect(request).toHaveBeenCalledWith(
      "/api/v1/admin/reports/report%2Fid/transition",
      {
        method: "POST",
        body: JSON.stringify({
          action: "RETURN",
          comment: "Add the outcome evidence",
        }),
      }
    )
  })
})
