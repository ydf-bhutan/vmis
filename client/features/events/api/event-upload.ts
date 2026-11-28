import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import type { ApiResponse } from "@/lib/api/types"

type UploadSession = {
  file_id: string
  upload_session_id: string
  upload_type: "SINGLE" | "MULTIPART"
  upload_url: string | null
  required_headers: Record<string, string>
  part_size_bytes: number | null
  total_parts: number | null
}
const MAX_BYTES = 10 * 1024 * 1024
const MAX_REPORT_IMAGE_BYTES = 5 * 1024 * 1024

function safeUrl(value: string) {
  const url = new URL(value)
  if (
    url.username ||
    url.password ||
    (url.protocol !== "https:" &&
      !(
        process.env.NODE_ENV === "development" &&
        url.protocol === "http:" &&
        ["localhost", "127.0.0.1"].includes(url.hostname)
      ))
  )
    throw new Error("Invalid file upload address")
  return value
}

async function put(url: string, headers: Record<string, string>, body: Blob) {
  const response = await fetch(safeUrl(url), {
    method: "PUT",
    headers,
    body,
    credentials: "omit",
    redirect: "error",
    referrerPolicy: "no-referrer",
  })
  if (!response.ok) throw new Error("File upload failed. Try again.")
  return response
}

export function validateEventPdf(file: File) {
  if (!file.size || file.size > MAX_BYTES)
    return "Each PDF must be no larger than 10 MB."
  if (file.type !== "application/pdf" || !/\.pdf$/i.test(file.name))
    return "Choose a PDF file."
  return null
}

async function uploadFile(file: File, purpose: string) {
  const digest = await crypto.subtle.digest("SHA-256", await file.arrayBuffer())
  const checksum = Array.from(new Uint8Array(digest), (byte) =>
    byte.toString(16).padStart(2, "0")
  ).join("")
  const session = (
    await authenticatedApiRequest<ApiResponse<UploadSession>>(
      "/api/v1/files/uploads",
      {
        method: "POST",
        body: JSON.stringify({
          filename: file.name,
          content_type: file.type,
          size_bytes: file.size,
          purpose,
          checksum_sha256: checksum,
        }),
      }
    )
  ).data
  try {
    let result: { id: string; status: string }
    if (session.upload_type === "MULTIPART") {
      if (!session.part_size_bytes || !session.total_parts)
        throw new Error("Incomplete file upload details")
      const parts: { part_number: number; etag: string }[] = []
      for (
        let part_number = 1;
        part_number <= session.total_parts;
        part_number++
      ) {
        const part = (
          await authenticatedApiRequest<
            ApiResponse<{
              upload_url: string
              required_headers: Record<string, string>
            }>
          >(
            `/api/v1/files/multipart/${encodeURIComponent(session.upload_session_id)}/parts/${part_number}/presign`,
            { method: "POST" }
          )
        ).data
        const uploaded = await put(
          part.upload_url,
          part.required_headers,
          file.slice(
            (part_number - 1) * session.part_size_bytes,
            part_number * session.part_size_bytes
          )
        )
        const etag = uploaded.headers.get("ETag")
        if (!etag)
          throw new Error("Storage did not return an ETag for the file part")
        parts.push({ part_number, etag })
      }
      result = (
        await authenticatedApiRequest<
          ApiResponse<{ id: string; status: string }>
        >(
          `/api/v1/files/multipart/${encodeURIComponent(session.upload_session_id)}/complete`,
          { method: "POST", body: JSON.stringify({ parts }) }
        )
      ).data
    } else {
      if (!session.upload_url) throw new Error("Missing file upload address")
      await put(session.upload_url, session.required_headers, file)
      result = (
        await authenticatedApiRequest<
          ApiResponse<{ id: string; status: string }>
        >(
          `/api/v1/files/uploads/${encodeURIComponent(session.upload_session_id)}/complete`,
          { method: "POST" }
        )
      ).data
    }
    if (result.status !== "READY" || result.id !== session.file_id)
      throw new Error("File could not be verified. Upload it again.")
    return result.id
  } catch (cause) {
    if (session.upload_type === "MULTIPART")
      await authenticatedApiRequest(
        `/api/v1/files/multipart/${encodeURIComponent(session.upload_session_id)}/abort`,
        { method: "POST" }
      ).catch(() => undefined)
    await authenticatedApiRequest(
      `/api/v1/files/${encodeURIComponent(session.file_id)}`,
      { method: "DELETE" }
    ).catch(() => undefined)
    throw cause
  }
}

export async function uploadEventPdf(file: File) {
  const error = validateEventPdf(file)
  if (error) throw new Error(error)
  return uploadFile(file, "GENERAL_PRIVATE_DOCUMENT")
}

export function validateAttendanceAttachment(file: File) {
  if (!file.size || file.size > MAX_BYTES)
    return "Choose a file no larger than 10 MB."
  if (!new Set(["application/pdf", "image/png", "image/jpeg"]).has(file.type))
    return "Choose a PDF, PNG or JPEG file."
  return null
}

export async function uploadAttendanceAttachment(file: File) {
  const error = validateAttendanceAttachment(file)
  if (error) throw new Error(error)
  return uploadFile(file, "GENERAL_PRIVATE_DOCUMENT")
}

export function validateEventReportImage(file: File) {
  if (!file.size || file.size > MAX_REPORT_IMAGE_BYTES)
    return "Each image must be no larger than 5 MB."
  if (!new Set(["image/png", "image/jpeg"]).has(file.type))
    return "Choose a PNG or JPEG image."
  return null
}

export async function uploadEventReportImage(file: File) {
  const error = validateEventReportImage(file)
  if (error) throw new Error(error)
  return uploadFile(file, "GENERAL_PRIVATE_IMAGE")
}

export const validateEventBannerImage = validateEventReportImage

export async function uploadEventBannerImage(file: File) {
  const error = validateEventBannerImage(file)
  if (error) throw new Error(error)
  return uploadFile(file, "GENERAL_PRIVATE_IMAGE")
}

export async function uploadCertificateImage(file: File) {
  const error = validateEventReportImage(file)
  if (error) throw new Error(error)
  return uploadFile(file, "GENERAL_PRIVATE_IMAGE")
}
