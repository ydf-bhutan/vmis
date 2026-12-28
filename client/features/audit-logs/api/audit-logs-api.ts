import {
  authenticatedApiBlobRequest,
  authenticatedApiRequest as request,
} from "@/lib/api/authenticated-request"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"

type Identity = {
  id: string | null
  name: string
  email: string | null
  type: string
  roles: string[]
  scope: Record<string, string>
  source_unavailable: boolean | null
  live_user_url: string | null
}

export type RecordedAuditLog = {
  id: string
  created_at: string
  action: string
  entity_type: string
  entity_id: string
  actor: Identity
  target: Identity
  outcome: "succeeded" | "denied" | "failed" | "unavailable"
  reason_code: string | null
  correlation_id: string | null
  changes: Record<string, unknown>
}

export type AuditFilters = {
  search: string
  action: string
  actor_id: string
  target_id: string
  outcome: string
  start: string
  end: string
}

function queryString(page: number, filters: AuditFilters) {
  const query = new URLSearchParams({ page: String(page), page_size: "20" })
  for (const [key, value] of Object.entries(filters)) {
    if (!value.trim()) continue
    query.set(
      key,
      key === "start" || key === "end" ? `${value}T00:00:00Z` : value.trim()
    )
  }
  return query.toString()
}

export async function getAuditLogs(
  page: number,
  filters: AuditFilters,
  signal?: AbortSignal
) {
  return request<PaginatedApiResponse<RecordedAuditLog>>(
    `/api/v1/admin/audit-logs?${queryString(page, filters)}`,
    { signal }
  )
}

export async function getAuditLog(id: string, signal?: AbortSignal) {
  return (
    await request<ApiResponse<RecordedAuditLog>>(
      `/api/v1/admin/audit-logs/${encodeURIComponent(id)}`,
      { signal }
    )
  ).data
}

export async function exportAuditLogs(page: number, filters: AuditFilters) {
  return authenticatedApiBlobRequest(
    `/api/v1/admin/audit-logs/export?${queryString(page, filters)}`
  )
}
