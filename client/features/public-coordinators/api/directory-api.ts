import { authenticatedApiRequest as request } from "@/lib/api/authenticated-request"
import { apiRequest } from "@/lib/api/http"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import type {
  Content,
  Profile,
  ProfileSummary,
  PublicCoordinator,
} from "../types"

export const adminBase = "/api/v1/admin/public-coordinators"
export const ownBase = "/api/v1/me/public-coordinator-profile"
export function profileBase(id?: string) {
  return id ? `${adminBase}/${encodeURIComponent(id)}` : ownBase
}
export function coordinatorAvatarPath(id?: string) {
  return id
    ? `/api/v1/admin/coordinators/${encodeURIComponent(id)}/avatar-url`
    : "/api/v1/me/avatar"
}
export function listProfiles(params: URLSearchParams, signal?: AbortSignal) {
  return request<PaginatedApiResponse<ProfileSummary>>(
    `${adminBase}?${params}`,
    {
      signal,
      cache: "no-store",
    }
  )
}
export async function getProfile(id?: string, signal?: AbortSignal) {
  return (
    await request<ApiResponse<Profile>>(profileBase(id), {
      signal,
      cache: "no-store",
    })
  ).data
}
export async function saveProfile(content: Content, id?: string) {
  return (
    await request<ApiResponse<Profile>>(profileBase(id), {
      method: "PUT",
      body: JSON.stringify(content),
    })
  ).data
}
export type ProfileAction =
  "submit" | "hide" | "publish" | "publish-now" | "request-changes" | "reject"
export async function profileAction(
  id: string | undefined,
  version: number,
  action: ProfileAction,
  feedback?: string
) {
  const review = ["publish", "request-changes", "reject"].includes(action)
  // "publish-now" publishes without a coordinator submission (reviewers only).
  const path = review ? "review" : action === "publish-now" ? "publish" : action
  return (
    await request<ApiResponse<Profile>>(`${profileBase(id)}/${path}`, {
      method: "POST",
      body: JSON.stringify(
        review ? { version, action, feedback } : { version }
      ),
    })
  ).data
}
export function listPublicCoordinators(
  params: URLSearchParams,
  signal?: AbortSignal
) {
  return apiRequest<PaginatedApiResponse<PublicCoordinator>>(
    `/api/v1/public/coordinators?${params}`,
    { signal, cache: "no-store" }
  )
}
export async function directoryOptions(signal?: AbortSignal) {
  return (
    await apiRequest<
      ApiResponse<{ dzongkhags: string[]; organizations: string[] }>
    >("/api/v1/public/coordinators/options", { signal, cache: "no-store" })
  ).data
}
export function safePortraitUrl(value: string) {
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
    throw new Error("Invalid portrait address")
  return value
}
export async function portraitUrl(
  path: string,
  privatePreview = false,
  signal?: AbortSignal
) {
  const response = privatePreview
    ? await request<ApiResponse<{ download_url: string }>>(path, {
        signal,
        cache: "no-store",
      })
    : await apiRequest<ApiResponse<{ download_url: string }>>(path, {
        signal,
        cache: "no-store",
      })
  return safePortraitUrl(response.data.download_url)
}

export async function publicCoordinatorEligibility(signal?: AbortSignal) {
  return (
    await request<ApiResponse<{ eligible: boolean }>>(
      "/api/v1/me/public-coordinator-eligibility",
      { signal, cache: "no-store" }
    )
  ).data.eligible
}
