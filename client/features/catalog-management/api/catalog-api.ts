import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import type { CatalogInput, CatalogKind, CatalogRecord } from "../types/catalog"

export type CatalogFilters = {
  page: number
  search: string
  status: "all" | "active" | "inactive"
  sort_order?: "asc" | "desc"
}

export const catalogKeys = {
  all: (kind: CatalogKind) => ["managed-catalogs", kind] as const,
  list: (kind: CatalogKind, filters: CatalogFilters, ownerId?: string) =>
    [...catalogKeys.all(kind), ownerId, "list", filters] as const,
  detail: (kind: CatalogKind, id: string, ownerId?: string) =>
    [...catalogKeys.all(kind), ownerId, "detail", id] as const,
}

export function listCatalog(
  kind: CatalogKind,
  filters: CatalogFilters,
  signal?: AbortSignal
) {
  const query = new URLSearchParams({
    page: String(filters.page),
    page_size: "10",
    search: filters.search,
    sort_by: "name",
    sort_order: filters.sort_order ?? "asc",
  })
  if (filters.status !== "all")
    query.set("is_active", String(filters.status === "active"))
  return authenticatedApiRequest<PaginatedApiResponse<CatalogRecord>>(
    `/api/v1/${kind}?${query}`,
    { signal }
  )
}

export async function getCatalogRecord(
  kind: CatalogKind,
  id: string,
  signal?: AbortSignal
) {
  const response = await authenticatedApiRequest<ApiResponse<CatalogRecord>>(
    `/api/v1/${kind}/${encodeURIComponent(id)}`,
    { signal }
  )
  return response.data
}

export async function saveCatalogRecord(
  kind: CatalogKind,
  input: CatalogInput,
  id?: string
) {
  const response = await authenticatedApiRequest<ApiResponse<CatalogRecord>>(
    `/api/v1/${kind}${id ? `/${encodeURIComponent(id)}` : ""}`,
    { method: id ? "PUT" : "POST", body: JSON.stringify(input) }
  )
  return response.data
}

export async function setCatalogStatus(
  kind: CatalogKind,
  id: string,
  active: boolean
) {
  const response = await authenticatedApiRequest<ApiResponse<CatalogRecord>>(
    `/api/v1/${kind}/${encodeURIComponent(id)}/status`,
    { method: "PATCH", body: JSON.stringify({ is_active: active }) }
  )
  return response.data
}

export function deleteCatalogRecord(kind: CatalogKind, id: string) {
  return authenticatedApiRequest<ApiResponse<null>>(
    `/api/v1/${kind}/${encodeURIComponent(id)}`,
    { method: "DELETE" }
  )
}
