import { describe, expect, it, vi } from "vitest"
import {
  authenticatedApiBlobRequest,
  authenticatedApiRequest,
} from "@/lib/api/authenticated-request"
import {
  exportReportRows,
  getReportRows,
  getReportsOverview,
  recordPdfExport,
  transitionReport,
} from "./api"

vi.mock("@/lib/api/authenticated-request", () => ({
  authenticatedApiBlobRequest: vi.fn(),
  authenticatedApiRequest: vi.fn(),
}))

const request = vi.mocked(authenticatedApiRequest)
const blobRequest = vi.mocked(authenticatedApiBlobRequest)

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

  it("requests a real Excel workbook with the active filters", async () => {
    blobRequest.mockResolvedValueOnce(new Blob())
    await exportReportRows(
      "events",
      "camp",
      {
        period: "yearly",
        date_from: "2026-01-01",
        date_to: "2026-12-31",
        organization_id: "",
        dzongkhag_id: "dz-id",
        event_type_id: "",
        event_status: "COMPLETED",
      },
      "xlsx"
    )
    expect(blobRequest).toHaveBeenCalledWith(
      "/api/v1/admin/reports/export/events.xlsx?search=camp&sort_order=desc&period=yearly&date_from=2026-01-01&date_to=2026-12-31&dzongkhag_id=dz-id&event_status=COMPLETED"
    )
  })

  it("marks a browser-made list PDF for the audit history", async () => {
    blobRequest.mockResolvedValueOnce(new Blob())
    await exportReportRows(
      "events",
      "",
      { period: "monthly", date_from: "", date_to: "" } as never,
      "pdf"
    )
    expect(blobRequest).toHaveBeenLastCalledWith(
      "/api/v1/admin/reports/export/events.csv?sort_order=desc&period=monthly&output=pdf"
    )
  })

  it("records a browser-made report PDF", async () => {
    request.mockResolvedValueOnce(null as never)
    await recordPdfExport({ kind: "system", report_id: "report-id" })
    expect(request).toHaveBeenLastCalledWith(
      "/api/v1/admin/reports/pdf-exports",
      {
        method: "POST",
        body: JSON.stringify({ kind: "system", report_id: "report-id" }),
      }
    )
  })
})
