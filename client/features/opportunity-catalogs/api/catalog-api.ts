import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"

export type OpportunityCatalogKind = "gnh-pillars" | "sdgs" | "focus-areas"
export type OpportunityCatalogRecord = {
  id: string
  name: string
  description: string | null
  is_active: boolean
  created_at?: string
  updated_at?: string
}
export type OpportunityCatalogInput = {
  name: string
  description: string | null
}
export type OpportunityCatalogFilters = {
  page: number
  search: string
  status: "all" | "active" | "inactive"
  sort_by: "name"
  sort_order: "asc" | "desc"
}

export const opportunityCatalogKeys = {
  all: (kind: OpportunityCatalogKind) => ["opportunity-catalogs", kind] as const,
  list: (kind: OpportunityCatalogKind, filters: OpportunityCatalogFilters, ownerId?: string) =>
    [...opportunityCatalogKeys.all(kind), ownerId, "list", filters] as const,
  detail: (kind: OpportunityCatalogKind, id: string, ownerId?: string) =>
    [...opportunityCatalogKeys.all(kind), ownerId, "detail", id] as const,
}

export async function listOpportunityCatalog(
  kind: OpportunityCatalogKind,
  filters: OpportunityCatalogFilters,
  signal?: AbortSignal
) {
  const params = new URLSearchParams({
    page: String(filters.page),
    page_size: "10",
    sort_by: filters.sort_by,
    sort_order: filters.sort_order,
  })
  if (filters.search) params.set("search", filters.search)
  if (filters.status !== "all")
    params.set("is_active", String(filters.status === "active"))
  return authenticatedApiRequest<PaginatedApiResponse<OpportunityCatalogRecord>>(
    `/api/v1/${kind}?${params.toString()}`,
    { signal }
  )
}

export async function getOpportunityCatalogRecord(
  kind: OpportunityCatalogKind,
  id: string,
  signal?: AbortSignal
) {
  const response = await authenticatedApiRequest<ApiResponse<OpportunityCatalogRecord>>(
    `/api/v1/${kind}/${encodeURIComponent(id)}`,
    { signal }
  )
  return response.data
}

export async function saveOpportunityCatalogRecord(
  kind: OpportunityCatalogKind,
  input: OpportunityCatalogInput,
  id?: string
) {
  const response = await authenticatedApiRequest<ApiResponse<OpportunityCatalogRecord>>(
    `/api/v1/${kind}${id ? `/${encodeURIComponent(id)}` : ""}`,
    { method: id ? "PUT" : "POST", body: JSON.stringify(input) }
  )
  return response.data
}

export async function setOpportunityCatalogStatus(
  kind: OpportunityCatalogKind,
  id: string,
  is_active: boolean
) {
  const response = await authenticatedApiRequest<ApiResponse<OpportunityCatalogRecord>>(
    `/api/v1/${kind}/${encodeURIComponent(id)}/status`,
    { method: "PATCH", body: JSON.stringify({ is_active }) }
  )
  return response.data
}

export function deleteOpportunityCatalogRecord(
  kind: OpportunityCatalogKind,
  id: string
) {
  return authenticatedApiRequest<ApiResponse<null>>(
    `/api/v1/${kind}/${encodeURIComponent(id)}`,
    { method: "DELETE" }
  )
}
