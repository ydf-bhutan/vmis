import { authenticatedApiRequest as request } from "@/lib/api/authenticated-request"
import { openDownload, uploadFile } from "@/lib/api/file-upload"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import type {
  ManagedResource,
  ResourceCreateInput,
  ResourceFilters,
  ResourceOptions,
  ResourceSummary,
  ResourceUpdateInput,
} from "../types/resource"

const base = "/api/v1/resources"

export async function getResourceOptions(signal?: AbortSignal) {
  return (
    await request<ApiResponse<ResourceOptions>>(`${base}/options`, { signal })
  ).data
}

export function getResourceFilterCategories(
  page: number,
  search: string,
  signal?: AbortSignal
) {
  const params = new URLSearchParams({
    page: String(page),
    page_size: "20",
    search,
  })
  return request<PaginatedApiResponse<ResourceOptions["categories"][number]>>(
    `${base}/categories?${params}`,
    { signal }
  )
}

export function listManagedResources(
  filters: ResourceFilters,
  signal?: AbortSignal
) {
  const params = new URLSearchParams({
    page: String(filters.page),
    page_size: "10",
    search: filters.search,
    sort_by: filters.sort_by,
    sort_order: filters.sort_order,
  })
  if (filters.status !== "ALL") params.set("status", filters.status)
  if (filters.category_id !== "ALL") {
    params.set("category_id", filters.category_id)
  }
  if (filters.material_type && filters.material_type !== "ALL") {
    params.set("material_type", filters.material_type)
  }
  return request<PaginatedApiResponse<ResourceSummary>>(`${base}?${params}`, {
    signal,
  })
}

export async function getManagedResource(id: string, signal?: AbortSignal) {
  return (
    await request<ApiResponse<ManagedResource>>(
      `${base}/${encodeURIComponent(id)}`,
      {
        signal,
      }
    )
  ).data
}

export async function createResource(
  input: ResourceCreateInput,
  signal?: AbortSignal
) {
  return (
    await request<ApiResponse<ManagedResource>>(base, {
      method: "POST",
      body: JSON.stringify(input),
      signal,
    })
  ).data
}

export async function updateResource(
  id: string,
  input: ResourceUpdateInput,
  signal?: AbortSignal
) {
  return (
    await request<ApiResponse<ManagedResource>>(
      `${base}/${encodeURIComponent(id)}`,
      {
        method: "PATCH",
        body: JSON.stringify(input),
        signal,
      }
    )
  ).data
}

export async function setResourceActive(id: string, active: boolean) {
  const resource = await getManagedResource(id)
  if (resource.status === "ARCHIVED") {
    throw new Error("Restore the resource before changing its status.")
  }
  return updateResource(id, {
    name: resource.name,
    resource_category_id: resource.category.id,
    resource_date: resource.resource_date,
    description: resource.description,
    youtube_url: resource.youtube_video_id
      ? `https://www.youtube.com/watch?v=${resource.youtube_video_id}`
      : null,
    learning_platform_url: resource.learning_platform_url ?? null,
    access_all: resource.access_all,
    is_public: resource.is_public,
    role_ids: resource.roles.map((role) => role.id),
    status: active ? "ACTIVE" : "DRAFT",
    attachment_file_ids: [],
  })
}

export async function resourceAction(
  id: string,
  action: "archive" | "restore"
) {
  return (
    await request<ApiResponse<ManagedResource>>(
      `${base}/${encodeURIComponent(id)}/${action}`,
      { method: "POST" }
    )
  ).data
}

export async function deleteResource(id: string) {
  await request<void>(`${base}/${encodeURIComponent(id)}`, { method: "DELETE" })
}

export async function resourceAttachmentDownload(
  id: string,
  attachmentId: string
) {
  return (
    await request<ApiResponse<{ download_url: string }>>(
      `${base}/${encodeURIComponent(id)}/attachments/${encodeURIComponent(attachmentId)}`
    )
  ).data
}

export async function resourcePrimaryDownload(id: string) {
  return (
    await request<ApiResponse<{ download_url: string }>>(
      `${base}/${encodeURIComponent(id)}/download`
    )
  ).data
}

export function uploadResourceFile(
  file: File,
  onProgress?: (percent: number) => void,
  signal?: AbortSignal
) {
  return uploadFile(file, {
    purpose: "RESOURCE_ATTACHMENT",
    onProgress,
    signal,
  })
}

export { openDownload as openResourceDownload }
