import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import { ApiError } from "@/lib/api/http"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import type {
  ApiAuditLog,
  AuditLog,
} from "@/features/audit-logs/types/audit-log"

function label(value: string) {
  return value.includes("_")
    ? value
        .toLowerCase()
        .split("_")
        .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
        .join(" ")
    : value
}
export function mapAuditLog(record: ApiAuditLog): AuditLog {
  // The API does not expose actor email/role/organization or target names.
  // Do not fetch current profiles and present them as historical event context.
  return {
    id: record.id,
    timestamp: record.occurred_at,
    action: label(record.action),
    module: record.module,
    status: record.status,
    actor: {
      name:
        record.actor_name?.trim() ||
        (record.actor_user_id
          ? `User ${record.actor_user_id}`
          : "System / unknown actor"),
      email: "Not recorded",
      role: "Not recorded",
      school: "Not recorded",
    },
    target: {
      id: record.target_id ?? "Not recorded",
      type: record.target_type ? label(record.target_type) : "Not recorded",
      name: "Not recorded",
    },
    description:
      typeof record.metadata?.description === "string"
        ? record.metadata.description
        : "No action description was recorded by the API.",
    beforeData: record.before_data,
    afterData: record.after_data,
  }
}
export async function getAuditLogs(): Promise<AuditLog[]> {
  // Follow the existing users adapter convention: retrieve every API page.
  // This preserves complete actor-name search and CSV exports, since backend
  // search currently matches actor IDs but not names. No partial mock fallback.
  const records: AuditLog[] = []
  let page = 1
  while (true) {
    const response = await authenticatedApiRequest<
      PaginatedApiResponse<ApiAuditLog>
    >(`/api/v1/audit-logs?page=${page}&page_size=100`)
    records.push(...response.data.map(mapAuditLog))
    if (!response.meta.has_next) break
    if (!response.data.length || response.meta.page !== page)
      throw new Error("Invalid audit pagination response. Please refresh.")
    page += 1
  }
  return records
}
export async function getAuditLog(id: string): Promise<AuditLog | null> {
  if (
    !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(id)
  )
    return null
  try {
    const response = await authenticatedApiRequest<ApiResponse<ApiAuditLog>>(
      `/api/v1/audit-logs/${encodeURIComponent(id)}`
    )
    return mapAuditLog(response.data)
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null
    throw error
  }
}
