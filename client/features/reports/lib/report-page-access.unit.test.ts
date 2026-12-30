import { describe, expect, it } from "vitest"
import { canOpenReportPage } from "./report-page-access"

describe("report pages by role", () => {
  it("offers only the reports the server returns for the role", () => {
    expect(canOpenReportPage("CLUSTER_COORDINATOR", "my-reports")).toBe(true)
    expect(canOpenReportPage("CLUSTER_COORDINATOR", "clusters")).toBe(false)
    expect(canOpenReportPage("CLUSTER_COORDINATOR", "consolidated")).toBe(false)
    expect(canOpenReportPage("DZONGKHAG_COORDINATOR", "clusters")).toBe(true)
    expect(canOpenReportPage("DZONGKHAG_COORDINATOR", "dzongkhags")).toBe(false)
    expect(canOpenReportPage("DZONGKHAG_COORDINATOR", "my-reports")).toBe(false)
    expect(canOpenReportPage("ADMIN", "dzongkhags")).toBe(true)
    expect(canOpenReportPage("ADMIN", "my-reports")).toBe(false)
  })

  it("keeps system reports for administrators", () => {
    expect(canOpenReportPage("ADMIN", "system")).toBe(true)
    expect(canOpenReportPage("DZONGKHAG_COORDINATOR", "system")).toBe(false)
  })

  it("refuses custom roles, which use the programme overview instead", () => {
    expect(canOpenReportPage(null, "events")).toBe(false)
  })
})
