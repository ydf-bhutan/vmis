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
} from "./types"

function query(values: Record<string, string | number>) {
  const params = new URLSearchParams()
  Object.entries(values).forEach(([key, value]) => {
    if (value !== "") params.set(key, String(value))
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
  filters: ReportFilters
) {
  return authenticatedApiBlobRequest(
    `/api/v1/admin/reports/export/${kind}.csv?${query({ search, sort_order: "desc", ...filters })}`
  )
}

export function transitionReport(
  reportId: string,
  action: "FORWARD" | "RETURN" | "APPROVE" | "RESUBMIT",
  comment?: string
) {
  return authenticatedApiRequest(
    `/api/v1/admin/reports/${encodeURIComponent(reportId)}/transition`,
    {
      method: "POST",
      body: JSON.stringify({ action, ...(comment ? { comment } : {}) }),
    }
  )
}
