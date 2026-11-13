import { authenticatedApiRequest as request } from "@/lib/api/authenticated-request"
import type { ApiResponse } from "@/lib/api/types"
import { safePortraitUrl } from "./directory-api"

export function portraitError(file: File) {
  if (!file.size || file.size > 5 * 1024 * 1024)
    return "Choose a portrait no larger than 5 MB."
  if (!(
    (file.type === "image/jpeg" && /\.jpe?g$/i.test(file.name)) ||
    (file.type === "image/png" && /\.png$/i.test(file.name))
  ))
    return "Choose a JPEG or PNG portrait."
  return null
}
export async function uploadPortrait(file: File) {
  const error = portraitError(file)
  if (error) throw new Error(error)
  const digest = await crypto.subtle.digest("SHA-256", await file.arrayBuffer())
  const checksum = Array.from(new Uint8Array(digest), (b) =>
    b.toString(16).padStart(2, "0")
  ).join("")
  const session = (
    await request<
      ApiResponse<{
        file_id: string
        upload_session_id: string
        upload_url: string
        required_headers: Record<string, string>
      }>
    >("/api/v1/files/uploads", {
      method: "POST",
      body: JSON.stringify({
        filename: file.name,
        content_type: file.type,
        size_bytes: file.size,
        checksum_sha256: checksum,
        purpose: "COORDINATOR_PUBLIC_PORTRAIT",
      }),
    })
  ).data
  try {
    const result = await fetch(safePortraitUrl(session.upload_url), {
      method: "PUT",
      headers: session.required_headers,
      body: file,
      credentials: "omit",
      redirect: "error",
      referrerPolicy: "no-referrer",
    })
    if (!result.ok) throw new Error("Portrait upload failed. Try again.")
    const ready = (
      await request<ApiResponse<{ id: string; status: string }>>(
        `/api/v1/files/uploads/${encodeURIComponent(session.upload_session_id)}/complete`,
        { method: "POST" }
      )
    ).data
    if (ready.id !== session.file_id || ready.status !== "READY")
      throw new Error("Portrait verification failed.")
    return ready.id
  } catch (error) {
    await request(`/api/v1/files/${encodeURIComponent(session.file_id)}`, {
      method: "DELETE",
    }).catch(() => undefined)
    throw error
  }
}
