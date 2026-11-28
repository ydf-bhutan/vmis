import { authenticatedApiRequest as request } from "@/lib/api/authenticated-request"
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

export async function createResource(input: ResourceCreateInput) {
  return (
    await request<ApiResponse<ManagedResource>>(base, {
      method: "POST",
      body: JSON.stringify(input),
    })
  ).data
}

export async function updateResource(id: string, input: ResourceUpdateInput) {
  return (
    await request<ApiResponse<ManagedResource>>(
      `${base}/${encodeURIComponent(id)}`,
      {
        method: "PATCH",
        body: JSON.stringify(input),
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

type UploadSession = {
  file_id: string
  upload_session_id: string
  upload_type: "SINGLE" | "MULTIPART"
  upload_url: string | null
  required_headers: Record<string, string>
}

export async function uploadResourceFile(
  file: File,
  onProgress?: (percent: number) => void
) {
  const created = (
    await request<ApiResponse<UploadSession>>("/api/v1/files/uploads", {
      method: "POST",
      body: JSON.stringify({
        filename: file.name,
        content_type: file.type,
        size_bytes: file.size,
        purpose: "RESOURCE_ATTACHMENT",
      }),
    })
  ).data
  if (created.upload_type !== "SINGLE" || !created.upload_url) {
    throw new Error("Files up to 10 MB must use a single upload session.")
  }
  await new Promise<void>((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open("PUT", created.upload_url!)
    Object.entries(created.required_headers).forEach(([key, value]) =>
      xhr.setRequestHeader(key, value)
    )
    xhr.upload.onprogress = (event) =>
      event.lengthComputable &&
      onProgress?.(Math.round((event.loaded / event.total) * 100))
    xhr.onload = () =>
      xhr.status >= 200 && xhr.status < 300
        ? resolve()
        : reject(new Error("Attachment upload failed."))
    xhr.onerror = () => reject(new Error("Attachment upload failed."))
    xhr.send(file)
  })
  await request(
    `/api/v1/files/uploads/${encodeURIComponent(created.upload_session_id)}/complete`,
    { method: "POST" }
  )
  onProgress?.(100)
  return created.file_id
}

export function openResourceDownload(url: string) {
  const parsed = new URL(url)
  if (
    parsed.protocol !== "https:" &&
    !(
      process.env.NODE_ENV === "development" &&
      ["localhost", "127.0.0.1"].includes(parsed.hostname)
    )
  ) {
    throw new Error("The download destination is not trusted.")
  }
  window.location.assign(parsed.toString())
}
