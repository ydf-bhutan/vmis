import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import type { ApiResponse } from "@/lib/api/types"

type Upload = {
  file_id: string
  upload_session_id: string
  upload_type: "SINGLE" | "MULTIPART"
  upload_url: string | null
  required_headers: Record<string, string>
  part_size_bytes: number | null
  total_parts: number | null
}
export function artworkError(file: File, maxBytes = 10 * 1024 * 1024) {
  if (!file.size || file.size > maxBytes)
    return `Choose artwork no larger than ${Math.floor(maxBytes / 1024 / 1024)} MB.`
  if (
    !(file.type === "image/png" && /\.png$/i.test(file.name)) &&
    !(file.type === "image/webp" && /\.webp$/i.test(file.name)) &&
    !(file.type === "image/svg+xml" && /\.svg$/i.test(file.name))
  )
    return "Choose a PNG, WebP, or SVG file."
  return null
}
export function safeArtworkUrl(value: string) {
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
    throw new Error("Invalid artwork address")
  return value
}
async function put(url: string, headers: Record<string, string>, body: Blob) {
  const result = await fetch(safeArtworkUrl(url), {
    method: "PUT",
    headers,
    body,
    credentials: "omit",
    redirect: "error",
    referrerPolicy: "no-referrer",
  })
  if (!result.ok) throw new Error("Artwork upload failed. Try again.")
  return result
}
export async function uploadBadgeArtwork(file: File, maxBytes: number) {
  const error = artworkError(file, maxBytes)
  if (error) throw new Error(error)
  const digest = await crypto.subtle.digest("SHA-256", await file.arrayBuffer())
  const checksum = Array.from(new Uint8Array(digest), (byte) =>
    byte.toString(16).padStart(2, "0")
  ).join("")
  const session = (
    await authenticatedApiRequest<ApiResponse<Upload>>(
      "/api/v1/files/uploads",
      {
        method: "POST",
        body: JSON.stringify({
          filename: file.name,
          content_type: file.type,
          size_bytes: file.size,
          purpose: "BADGE_ARTWORK",
          checksum_sha256: checksum,
        }),
      }
    )
  ).data
  try {
    let result: { id: string; status: string }
    if (session.upload_type === "MULTIPART") {
      if (!session.part_size_bytes || !session.total_parts)
        throw new Error("Incomplete artwork upload details")
      const parts = []
      for (let number = 1; number <= session.total_parts; number++) {
        const part = (
          await authenticatedApiRequest<
            ApiResponse<{
              upload_url: string
              required_headers: Record<string, string>
            }>
          >(
            `/api/v1/files/multipart/${encodeURIComponent(session.upload_session_id)}/parts/${number}/presign`,
            { method: "POST" }
          )
        ).data
        const response = await put(
          part.upload_url,
          part.required_headers,
          file.slice(
            (number - 1) * session.part_size_bytes,
            number * session.part_size_bytes
          )
        )
        const etag = response.headers.get("ETag")
        if (!etag)
          throw new Error("Artwork storage must expose the ETag header")
        parts.push({ part_number: number, etag })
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
      if (!session.upload_url) throw new Error("Missing artwork upload address")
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
      throw new Error("Artwork could not be verified. Choose another image.")
    return result.id
  } catch (error) {
    if (session.upload_type === "MULTIPART")
      await authenticatedApiRequest(
        `/api/v1/files/multipart/${encodeURIComponent(session.upload_session_id)}/abort`,
        { method: "POST" }
      ).catch(() => undefined)
    await authenticatedApiRequest(
      `/api/v1/files/${encodeURIComponent(session.file_id)}`,
      { method: "DELETE" }
    ).catch(() => undefined)
    throw error
  }
}
