import { authenticatedApiRequest as request } from "@/lib/api/authenticated-request"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import type {
  Announcement,
  AnnouncementCreateInput,
  AnnouncementFeed,
  AnnouncementFilters,
  AnnouncementReader,
  AnnouncementSummary,
  AnnouncementUpdateInput,
  AudienceOptions,
} from "../types/announcement"

const base = "/api/v1/announcements"

export async function getAnnouncementOptions(signal?: AbortSignal) {
  return (
    await request<ApiResponse<AudienceOptions>>(`${base}/options`, { signal })
  ).data
}
export function listAnnouncements(
  filters: AnnouncementFilters,
  signal?: AbortSignal
) {
  const params = new URLSearchParams({
    page: String(filters.page),
    page_size: "10",
    search: filters.search,
    sort_order: filters.sort_order,
  })
  if (filters.status !== "ALL") params.set("status", filters.status)
  if (filters.audience !== "ANY") params.set("audience", filters.audience)
  if (filters.unread_only) params.set("unread_only", "true")
  return request<PaginatedApiResponse<AnnouncementSummary>>(
    `${base}?${params}`,
    { signal }
  )
}
export async function getAnnouncement(id: string, signal?: AbortSignal) {
  return (
    await request<ApiResponse<Announcement>>(
      `${base}/${encodeURIComponent(id)}`,
      { signal }
    )
  ).data
}
export async function createAnnouncement(input: AnnouncementCreateInput) {
  return (
    await request<ApiResponse<Announcement>>(base, {
      method: "POST",
      body: JSON.stringify(input),
    })
  ).data
}
export async function updateAnnouncement(
  id: string,
  input: AnnouncementUpdateInput
) {
  return (
    await request<ApiResponse<Announcement>>(
      `${base}/${encodeURIComponent(id)}`,
      { method: "PATCH", body: JSON.stringify(input) }
    )
  ).data
}
export async function announcementAction(
  id: string,
  action: "publish" | "cancel-schedule" | "archive",
  body?: object
) {
  return (
    await request<ApiResponse<Announcement>>(
      `${base}/${encodeURIComponent(id)}/${action}`,
      { method: "POST", body: body ? JSON.stringify(body) : undefined }
    )
  ).data
}
export async function deleteAnnouncement(id: string) {
  await request<void>(`${base}/${encodeURIComponent(id)}`, { method: "DELETE" })
}
export async function scheduleAnnouncement(id: string, scheduledAt: string) {
  return (
    await request<ApiResponse<Announcement>>(
      `${base}/${encodeURIComponent(id)}/schedule`,
      { method: "POST", body: JSON.stringify({ scheduled_at: scheduledAt }) }
    )
  ).data
}
export async function addAnnouncementAttachment(id: string, fileId: string) {
  return (
    await request<ApiResponse<Announcement>>(
      `${base}/${encodeURIComponent(id)}/attachments`,
      { method: "POST", body: JSON.stringify({ file_id: fileId }) }
    )
  ).data
}
export function attachmentPath(id: string, attachmentId: string) {
  return `${base}/${encodeURIComponent(id)}/attachments/${encodeURIComponent(attachmentId)}`
}
export async function attachmentDownload(id: string, attachmentId: string) {
  return (
    await request<ApiResponse<{ download_url: string }>>(
      attachmentPath(id, attachmentId)
    )
  ).data
}
export async function getAnnouncementFeed(signal?: AbortSignal) {
  return (
    await request<ApiResponse<AnnouncementFeed>>(`${base}/feed?limit=3`, {
      signal,
    })
  ).data
}
export async function markAnnouncementRead(id: string) {
  await request<void>(`${base}/${encodeURIComponent(id)}/read`, {
    method: "POST",
  })
}
export async function markAllAnnouncementsRead() {
  return (
    await request<ApiResponse<{ marked: number }>>(`${base}/read-all`, {
      method: "POST",
    })
  ).data
}
export function listAnnouncementReaders(
  id: string,
  page: number,
  signal?: AbortSignal
) {
  const params = new URLSearchParams({ page: String(page), page_size: "10" })
  return request<PaginatedApiResponse<AnnouncementReader>>(
    `${base}/${encodeURIComponent(id)}/readers?${params}`,
    { signal }
  )
}

type UploadSession = {
  file_id: string
  upload_session_id: string
  upload_type: "SINGLE" | "MULTIPART"
  upload_url: string | null
  required_headers: Record<string, string>
  part_size_bytes: number | null
  total_parts: number | null
}

export async function uploadAnnouncementFile(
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
        purpose: "ANNOUNCEMENT_ATTACHMENT",
      }),
    })
  ).data
  if (created.upload_type !== "SINGLE" || !created.upload_url) {
    throw new Error(
      "This attachment requires multipart upload, which is unavailable for files up to 10 MB."
    )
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

export function openTrustedDownload(url: string) {
  const parsed = new URL(url)
  if (
    parsed.protocol !== "https:" &&
    !(
      process.env.NODE_ENV === "development" &&
      ["localhost", "127.0.0.1"].includes(parsed.hostname)
    )
  )
    throw new Error("The download destination is not trusted.")
  window.location.assign(parsed.toString())
}
