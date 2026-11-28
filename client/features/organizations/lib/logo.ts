import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import type { ApiResponse } from "@/lib/api/types"

export const LOGO_MAX_BYTES = 2 * 1024 * 1024
export function logoFileError(file: File): string | null {
  if (!file.size || file.size > LOGO_MAX_BYTES)
    return "Choose a logo no larger than 2 MB."
  if (
    !["image/jpeg", "image/png"].includes(file.type) ||
    !(file.type === "image/png" ? /\.png$/i : /\.jpe?g$/i).test(file.name)
  )
    return "Choose a JPEG or PNG logo. SVG and animated images are not supported."
  return null
}

export async function uploadOrganizationLogo(file: File): Promise<string> {
  const error = logoFileError(file)
  if (error) throw new Error(error)
  const session = (
    await authenticatedApiRequest<
      ApiResponse<{
        upload_session_id: string
        upload_type: string
        upload_url: string
        required_headers: Record<string, string>
      }>
    >("/api/v1/files/uploads", {
      method: "POST",
      body: JSON.stringify({
        filename: file.name,
        content_type: file.type,
        size_bytes: file.size,
        purpose: "ORGANIZATION_LOGO",
      }),
    })
  ).data

  const url = new URL(session.upload_url)
  if (
    session.upload_type !== "SINGLE" ||
    url.username ||
    url.password ||
    (url.protocol !== "https:" &&
      !(
        process.env.NODE_ENV === "development" &&
        url.protocol === "http:" &&
        ["localhost", "127.0.0.1"].includes(url.hostname)
      ))
  )
    throw new Error("The upload service returned an invalid address.")
  const response = await fetch(url.toString(), {
    method: "PUT",
    headers: session.required_headers,
    body: file,
    credentials: "omit",
  })
  if (!response.ok)
    throw new Error("The logo could not be uploaded. Try again.")
  const ready = (
    await authenticatedApiRequest<ApiResponse<{ id: string; status: string }>>(
      `/api/v1/files/uploads/${session.upload_session_id}/complete`,
      {
        method: "POST",
      }
    )
  ).data
  if (ready.status !== "READY")
    throw new Error("The logo could not be verified.")
  return ready.id
}
