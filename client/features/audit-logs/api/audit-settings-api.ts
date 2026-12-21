import { authenticatedApiRequest as request } from "@/lib/api/authenticated-request"
import type { ApiResponse } from "@/lib/api/types"

export type RetentionOptions = {
  retention_days: number
  enabled: boolean
  schedule: "hourly" | "daily" | "weekly"
}
type CleanupRun = {
  id: string
  started_at: string
  finished_at: string | null
  cutoff: string
  status: string
  deleted_count: number
  failure_code: string | null
}
export type RetentionSettings = RetentionOptions & {
  version: number
  timezone: "UTC"
  updated_at: string | null
  next_run_at: string | null
  last_run: CleanupRun | null
  last_successful_run: CleanupRun | null
}
type Preview = { cutoff: string; eligible_count: number }

const path = "/api/v1/admin/audit-log-settings"

export async function getAuditSettings(signal?: AbortSignal) {
  return (await request<ApiResponse<RetentionSettings>>(path, { signal })).data
}

export async function previewAuditCleanup(draft: RetentionOptions) {
  return (
    await request<ApiResponse<Preview>>(`${path}/preview`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(draft),
    })
  ).data
}

export async function saveAuditSettings(
  draft: RetentionOptions,
  version: number,
  confirmed: boolean
) {
  return (
    await request<ApiResponse<RetentionSettings>>(path, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        ...draft,
        version,
        confirm_expiration: confirmed,
      }),
    })
  ).data
}
