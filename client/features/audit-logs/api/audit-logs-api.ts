import { authenticatedApiRequest as request } from "@/lib/api/authenticated-request"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import type { AuditLog } from "../types/audit-log"

type ApiAuditLog = {
  id: string
  created_at: string
  action: string
  entity_type: string
  entity_id: string
  actor: { id: string | null; name: string; email: string | null }
  target: { id: string; name: string; email: string | null }
  changes: Record<string, unknown>
}

function mapLog(log: ApiAuditLog): AuditLog {
  return {
    id: log.id,
    timestamp: log.created_at,
    action: log.action,
    module: log.entity_type,
    status: "SUCCESS",
    actor: {
      name: log.actor.name,
      email: log.actor.email ?? "",
      role: "",
      school: "",
    },
    target: { ...log.target, id: log.entity_id, type: log.entity_type },
    changes: log.changes,
    description:
      typeof log.changes.reason === "string"
        ? log.changes.reason
        : `${log.action.replaceAll("_", " ")} — ${log.entity_type.replaceAll("_", " ")}`,
  }
}

export const auditQueryKeys = {
  all: ["audit-logs"] as const,
  list: (page: number, search: string, action: string) =>
    ["audit-logs", "list", page, search, action] as const,
  detail: (id: string) => ["audit-logs", "detail", id] as const,
}

export async function getAuditLogs(
  page: number,
  search: string,
  action: string,
  signal?: AbortSignal
) {
  const query = new URLSearchParams({ page: String(page), page_size: "20" })
  if (search.trim()) query.set("search", search.trim())
  if (action !== "ALL") query.set("action", action)
  const response = await request<PaginatedApiResponse<ApiAuditLog>>(
    `/api/v1/admin/audit-logs?${query}`,
    { signal }
  )
  return { ...response, data: response.data.map(mapLog) }
}

export async function getAuditLog(id: string, signal?: AbortSignal) {
  return mapLog(
    (
      await request<ApiResponse<ApiAuditLog>>(
        `/api/v1/admin/audit-logs/${encodeURIComponent(id)}`,
        { signal }
      )
    ).data
  )
}
