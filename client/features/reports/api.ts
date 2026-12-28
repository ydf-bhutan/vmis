import {
  authenticatedApiBlobRequest,
  authenticatedApiRequest,
} from "@/lib/api/authenticated-request"
import type { ApiResponse } from "@/lib/api/types"
import type {
  ReportFilters,
  ReportKind,
  ReportRows,
  ReportsOverview,
  ConsolidatedPreview,
  ConsolidatedReport,
  ConsolidatedReportInput,
  SystemReport,
  SystemReportInput,
  SystemReportListItem,
} from "./types"
import type { PaginatedApiResponse } from "@/lib/api/types"

function query(values: Record<string, string | number | undefined>) {
  const params = new URLSearchParams()
  Object.entries(values).forEach(([key, value]) => {
    if (value !== "" && value !== undefined) params.set(key, String(value))
  })
  return params.toString()
}

export async function getReportsOverview(
  filters: ReportFilters,
  signal?: AbortSignal
) {
  return (
    await authenticatedApiRequest<ApiResponse<ReportsOverview>>(
      `/api/v1/admin/reports/overview?${query(filters)}`,
      { signal }
    )
  ).data
}

export function exportReportsOverview(filters: ReportFilters) {
  return authenticatedApiBlobRequest(
    `/api/v1/admin/reports/overview/export.xlsx?${query(filters)}`
  )
}

export function getReportRows(
  kind: ReportKind,
  page: number,
  pageSize: number,
  search: string,
  sortOrder: "asc" | "desc",
  filters: ReportFilters,
  signal?: AbortSignal
) {
  return authenticatedApiRequest<ReportRows>(
    `/api/v1/admin/reports/${kind}?${query({ page, page_size: pageSize, search, sort_order: sortOrder, ...filters })}`,
    { signal }
  )
}

export function exportReportRows(
  kind: ReportKind,
  search: string,
  filters: ReportFilters,
  format: "csv" | "xlsx" | "docx" | "pdf" = "csv"
) {
  // The browser lays out PDFs from the CSV rows. `output` keeps the audit entry accurate.
  const extension = format === "pdf" ? "csv" : format
  return authenticatedApiBlobRequest(
    `/api/v1/admin/reports/export/${kind}.${extension}?${query({ search, sort_order: "desc", ...filters, ...(format === "pdf" ? { output: "pdf" } : {}) })}`
  )
}

export function transitionReport(
  reportId: string,
  action: "FORWARD" | "RETURN" | "APPROVE" | "RESUBMIT",
  comment?: string,
  submittedAt?: string
) {
  return authenticatedApiRequest(
    `/api/v1/admin/reports/${encodeURIComponent(reportId)}/transition`,
    {
      method: "POST",
      body: JSON.stringify({
        action,
        ...(comment ? { comment } : {}),
        submitted_at: submittedAt,
      }),
    }
  )
}

export async function getConsolidatedPreview(
  filters: Pick<ReportFilters, "dzongkhag_id" | "date_from" | "date_to">,
  signal?: AbortSignal
) {
  return (
    await authenticatedApiRequest<ApiResponse<ConsolidatedPreview>>(
      `/api/v1/admin/reports/consolidated/preview?${query(filters)}`,
      { signal }
    )
  ).data
}

export async function saveConsolidatedReport(
  input: ConsolidatedReportInput,
  reportId?: string | null
) {
  return (
    await authenticatedApiRequest<ApiResponse<ConsolidatedReport>>(
      reportId
        ? `/api/v1/admin/reports/consolidated/${encodeURIComponent(reportId)}`
        : "/api/v1/admin/reports/consolidated",
      { method: reportId ? "PUT" : "POST", body: JSON.stringify(input) }
    )
  ).data
}

export async function getConsolidatedReport(
  reportId: string,
  signal?: AbortSignal
) {
  return (
    await authenticatedApiRequest<ApiResponse<ConsolidatedReport>>(
      `/api/v1/admin/reports/consolidated/${encodeURIComponent(reportId)}`,
      { signal }
    )
  ).data
}

export function deleteConsolidatedReport(reportId: string) {
  return authenticatedApiRequest(
    `/api/v1/admin/reports/consolidated/${encodeURIComponent(reportId)}`,
    { method: "DELETE" }
  )
}

export function transitionConsolidatedReport(
  reportId: string,
  action: "APPROVE" | "RETURN",
  comment?: string
) {
  return authenticatedApiRequest(
    `/api/v1/admin/reports/consolidated/${encodeURIComponent(reportId)}/transition`,
    {
      method: "POST",
      body: JSON.stringify({ action, ...(comment ? { comment } : {}) }),
    }
  )
}

export function getSystemReports(
  page: number,
  pageSize: number,
  search: string,
  filters: ReportFilters,
  signal?: AbortSignal
) {
  return authenticatedApiRequest<PaginatedApiResponse<SystemReportListItem>>(
    `/api/v1/admin/reports/system?${query({ page, page_size: pageSize, search, date_from: filters.date_from, date_to: filters.date_to })}`,
    { signal }
  )
}

export async function saveSystemReport(
  input: SystemReportInput,
  reportId?: string
) {
  return (
    await authenticatedApiRequest<ApiResponse<SystemReport>>(
      reportId
        ? `/api/v1/admin/reports/system/${encodeURIComponent(reportId)}`
        : "/api/v1/admin/reports/system",
      { method: reportId ? "PUT" : "POST", body: JSON.stringify(input) }
    )
  ).data
}

export async function getSystemReport(reportId: string, signal?: AbortSignal) {
  return (
    await authenticatedApiRequest<ApiResponse<SystemReport>>(
      `/api/v1/admin/reports/system/${encodeURIComponent(reportId)}`,
      { signal }
    )
  ).data
}

export function deleteSystemReport(reportId: string) {
  return authenticatedApiRequest(
    `/api/v1/admin/reports/system/${encodeURIComponent(reportId)}`,
    { method: "DELETE" }
  )
}

/** Record a PDF in the audit history before the browser creates it. */
export function recordPdfExport(
  report: { kind: "overview" } | { kind: "system"; report_id: string }
) {
  return authenticatedApiRequest<null>("/api/v1/admin/reports/pdf-exports", {
    method: "POST",
    body: JSON.stringify(report),
  })
}

export function exportSystemReportXlsx(reportId: string) {
  return authenticatedApiBlobRequest(
    `/api/v1/admin/reports/system/${encodeURIComponent(reportId)}/export.xlsx`
  )
}

export function exportSystemReportDocx(reportId: string) {
  return authenticatedApiBlobRequest(
    `/api/v1/admin/reports/system/${encodeURIComponent(reportId)}/export.docx`
  )
}
