import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import type { ApiResponse } from "@/lib/api/types"
import type { AccountSettings, PersonalProfileInput } from "../types/account"

export async function getAccountSettings(signal?: AbortSignal) {
  return (
    await authenticatedApiRequest<ApiResponse<AccountSettings>>(
      "/api/v1/me/account",
      { signal }
    )
  ).data
}
export async function updateMyProfile(input: PersonalProfileInput) {
  return authenticatedApiRequest("/api/v1/me/profile", {
    method: "PATCH",
    body: JSON.stringify(input),
  })
}
export async function updateMyVolunteerTerm(volunteerTermId: string | null) {
  return authenticatedApiRequest("/api/v1/me/volunteer-profile", {
    method: "PATCH",
    body: JSON.stringify({ volunteer_term_id: volunteerTermId }),
  })
}
export async function changeMyPassword(
  currentPassword: string,
  newPassword: string
) {
  return authenticatedApiRequest<ApiResponse<null>>(
    "/api/v1/auth/change-password",
    {
      method: "POST",
      body: JSON.stringify({
        current_password: currentPassword,
        new_password: newPassword,
      }),
    }
  )
}

export type AvatarDownload = {
  file_id: string
  download_url: string
  expires_at: string
}
export async function getMyAvatar(signal?: AbortSignal) {
  return (
    await authenticatedApiRequest<ApiResponse<AvatarDownload | null>>(
      "/api/v1/me/avatar",
      { signal }
    )
  ).data
}
export async function setMyAvatar(fileId: string) {
  return authenticatedApiRequest("/api/v1/me/avatar", {
    method: "PATCH",
    body: JSON.stringify({ file_id: fileId }),
  })
}
export async function removeMyAvatar() {
  return authenticatedApiRequest("/api/v1/me/avatar", { method: "DELETE" })
}

export const AVATAR_MAX_BYTES = 5 * 1024 * 1024
export function avatarFileError(file: File): string | null {
  if (!file.size || file.size > AVATAR_MAX_BYTES)
    return "Choose an image no larger than 5 MB."
  if (
    !["image/jpeg", "image/png"].includes(file.type) ||
    !(file.type === "image/jpeg" ? /\.jpe?g$/i : /\.png$/i).test(file.name)
  )
    return "Choose a JPEG or PNG image."
  return null
}

export async function uploadMyAvatar(file: File): Promise<string> {
  const error = avatarFileError(file)
  if (error) throw new Error(error)
  const digest = await crypto.subtle.digest("SHA-256", await file.arrayBuffer())
  const checksum = Array.from(new Uint8Array(digest), (byte) =>
    byte.toString(16).padStart(2, "0")
  ).join("")
  const session = (
    await authenticatedApiRequest<
      ApiResponse<{
        file_id: string
        upload_session_id: string
        upload_type: string
        upload_url: string | null
        required_headers: Record<string, string>
      }>
    >("/api/v1/files/uploads", {
      method: "POST",
      body: JSON.stringify({
        filename: file.name,
        content_type: file.type,
        size_bytes: file.size,
        checksum_sha256: checksum,
        purpose: "USER_AVATAR",
      }),
    })
  ).data
  try {
    if (session.upload_type !== "SINGLE" || !session.upload_url)
      throw new Error(
        "The upload service did not provide a photo upload address."
      )
    const url = new URL(session.upload_url)
    if (
      url.username ||
      url.password ||
      (url.protocol !== "https:" &&
        !(process.env.NODE_ENV === "development" && url.protocol === "http:"))
    )
      throw new Error("The photo upload address is invalid.")
    try {
      const result = await fetch(session.upload_url, {
        method: "PUT",
        body: file,
        headers: session.required_headers,
        credentials: "omit",
        redirect: "error",
        referrerPolicy: "no-referrer",
      })
      if (!result.ok) throw new Error("Upload failed")
    } catch {
      throw new Error(
        "Your photo could not be uploaded. Check your connection and try again."
      )
    }
    const result = (
      await authenticatedApiRequest<
        ApiResponse<{ id: string; status: string }>
      >(
        `/api/v1/files/uploads/${encodeURIComponent(session.upload_session_id)}/complete`,
        { method: "POST" }
      )
    ).data
    if (result.status !== "READY" || result.id !== session.file_id)
      throw new Error(
        "Your photo could not be verified. Choose another image or try again."
      )
    return result.id
  } catch (cause) {
    await authenticatedApiRequest(
      `/api/v1/files/${encodeURIComponent(session.file_id)}`,
      { method: "DELETE" }
    ).catch(() => undefined)
    throw cause
  }
}
