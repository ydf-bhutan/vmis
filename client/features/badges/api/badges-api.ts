import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import type {
  BadgeFilters,
  BadgeOptions,
  BadgeRule,
  BadgeRuleInput,
} from "../types/badge-rule"

const base = "/api/v1/badge-rules"
export async function badgeOptions(signal?: AbortSignal) {
  return (
    await authenticatedApiRequest<ApiResponse<BadgeOptions>>(
      `${base}/options`,
      { signal }
    )
  ).data
}
export function listBadgeRules(filters: BadgeFilters, signal?: AbortSignal) {
  const params = new URLSearchParams({
    page: String(filters.page),
    page_size: "10",
    search: filters.search,
    sort_by: "name",
    sort_order: filters.sort_order ?? "asc",
  })
  if (filters.status !== "all")
    params.set("is_active", String(filters.status === "active"))
  if (filters.recipient !== "all")
    params.set("eligible_user_type", filters.recipient)
  if (filters.measurement !== "all")
    params.set("measurement_type", filters.measurement)
  if (filters.method !== "all") params.set("award_method", filters.method)
  return authenticatedApiRequest<PaginatedApiResponse<BadgeRule>>(
    `${base}?${params}`,
    { signal }
  )
}
export async function getBadgeRule(id: string, signal?: AbortSignal) {
  return (
    await authenticatedApiRequest<ApiResponse<BadgeRule>>(
      `${base}/${encodeURIComponent(id)}`,
      { signal }
    )
  ).data
}
export async function saveBadgeRule(input: BadgeRuleInput, id?: string) {
  return (
    await authenticatedApiRequest<ApiResponse<BadgeRule>>(
      `${base}${id ? `/${encodeURIComponent(id)}` : ""}`,
      { method: id ? "PUT" : "POST", body: JSON.stringify(input) }
    )
  ).data
}
export async function setBadgeStatus(id: string, active: boolean) {
  return (
    await authenticatedApiRequest<ApiResponse<BadgeRule>>(
      `${base}/${encodeURIComponent(id)}/status`,
      { method: "PATCH", body: JSON.stringify({ is_active: active }) }
    )
  ).data
}
export function deleteBadgeRule(id: string) {
  return authenticatedApiRequest<ApiResponse<null>>(
    `${base}/${encodeURIComponent(id)}`,
    { method: "DELETE" }
  )
}
export async function badgeArtwork(id: string, signal?: AbortSignal) {
  return (
    await authenticatedApiRequest<
      ApiResponse<{
        file_id: string
        download_url: string
        expires_at: string
      } | null>
    >(`${base}/${encodeURIComponent(id)}/artwork-url`, { signal })
  ).data
}
