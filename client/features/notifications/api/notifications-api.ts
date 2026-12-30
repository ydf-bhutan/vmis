import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import type { ApiResponse } from "@/lib/api/types"

export type Notification = {
  id: string
  message_id: string
  type: string
  category: string
  title: string
  body: string
  action_path: string | null
  read_at: string | null
  created_at: string
}
export type Inbox = ApiResponse<Notification[]> & {
  meta: { next_cursor: string | null; has_more: boolean; limit: number }
}
export type Preference = {
  category: "WORKFLOW" | "EVENT" | "RECOGNITION"
  in_app: boolean
  email: boolean
}
export function inbox(
  cursor?: string | null,
  unreadOnly = false,
  limit = 20,
  signal?: AbortSignal
) {
  const params = new URLSearchParams({
    limit: String(limit),
    unread_only: String(unreadOnly),
  })
  if (cursor) params.set("cursor", cursor)
  return authenticatedApiRequest<Inbox>(`/api/v1/me/notifications?${params}`, {
    signal,
  })
}
export async function unreadCount(signal?: AbortSignal) {
  return (
    await authenticatedApiRequest<ApiResponse<{ count: number }>>(
      "/api/v1/me/notifications/unread-count",
      { signal }
    )
  ).data.count
}
export function markRead(id: string, isRead = true) {
  return authenticatedApiRequest(
    `/api/v1/me/notifications/${encodeURIComponent(id)}/read`,
    { method: "PATCH", body: JSON.stringify({ is_read: isRead }) }
  )
}
/** `upTo` is the newest item on screen, so later arrivals stay unread. */
export function readAll(upTo: string) {
  return authenticatedApiRequest("/api/v1/me/notifications/read-all", {
    method: "POST",
    body: JSON.stringify({ up_to: upTo }),
  })
}
export function dismiss(id: string) {
  return authenticatedApiRequest(
    `/api/v1/me/notifications/${encodeURIComponent(id)}`,
    { method: "DELETE" }
  )
}
export async function getPreferences(signal?: AbortSignal) {
  return (
    await authenticatedApiRequest<ApiResponse<Preference[]>>(
      "/api/v1/me/notification-preferences",
      { signal }
    )
  ).data
}
export function setPreference(input: Preference) {
  return authenticatedApiRequest(
    `/api/v1/me/notification-preferences/${input.category}`,
    {
      method: "PUT",
      body: JSON.stringify({ in_app: input.in_app, email: input.email }),
    }
  )
}
export function safeActionPath(path: string | null) {
  return path &&
    path.startsWith("/") &&
    !path.startsWith("//") &&
    !path.includes("\\")
    ? path
    : null
}
