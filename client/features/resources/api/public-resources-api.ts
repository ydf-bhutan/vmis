import { apiRequest } from "@/lib/api/http"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import type {
  PublicResource,
  PublicResourceSummary,
  ResourceReference,
} from "../types/resource"

const base = "/api/v1/public/resources"

export type PublicResourceFilters = {
  search: string
  category: string
  material: "ALL" | "DOCUMENTS" | "VIDEOS" | "PLATFORMS"
  sort: "newest" | "oldest" | "title"
}

export const defaultPublicResourceFilters: PublicResourceFilters = {
  search: "",
  category: "ALL",
  material: "ALL",
  sort: "newest",
}

export function listPublicResources(
  filters: PublicResourceFilters,
  page: number,
  signal?: AbortSignal
) {
  const params = new URLSearchParams({
    page: String(page),
    page_size: "12",
    search: filters.search,
    sort_by: filters.sort === "title" ? "name" : "created_at",
    sort_order: filters.sort === "newest" ? "desc" : "asc",
  })
  if (filters.category !== "ALL") params.set("category_id", filters.category)
  if (filters.material !== "ALL") params.set("material_type", filters.material)
  return apiRequest<PaginatedApiResponse<PublicResourceSummary>>(
    `${base}?${params}`,
    { signal, cache: "no-store", credentials: "omit" }
  )
}

export function publicResourceCategories(page: number, signal?: AbortSignal) {
  return apiRequest<PaginatedApiResponse<ResourceReference>>(
    `${base}/categories?page=${page}&page_size=20`,
    { signal, cache: "no-store" }
  )
}

export async function getPublicResource(id: string, signal?: AbortSignal) {
  return (
    await apiRequest<ApiResponse<PublicResource>>(
      `${base}/${encodeURIComponent(id)}`,
      { signal, cache: "no-store", credentials: "omit" }
    )
  ).data
}

export async function publicResourceDownload(id: string, attachmentId: string) {
  return (
    await apiRequest<ApiResponse<{ download_url: string; expires_at: string }>>(
      `${base}/${encodeURIComponent(id)}/attachments/${encodeURIComponent(attachmentId)}`,
      { cache: "no-store" }
    )
  ).data
}

export async function publicResourcePreview(
  id: string,
  attachmentId: string,
  signal?: AbortSignal
) {
  return (
    await apiRequest<ApiResponse<{ download_url: string; expires_at: string }>>(
      `${base}/${encodeURIComponent(id)}/attachments/${encodeURIComponent(attachmentId)}/preview`,
      { signal }
    )
  ).data
}
