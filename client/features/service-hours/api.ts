import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import type { ApiResponse } from "@/lib/api/types"

export type ServiceHourEntry = {
  event_id: string
  event_title: string
  event_start_at: string | null
  event_end_at: string | null
  hours: number
  source: "EVENT_CREDIT" | "CHECK_IN_OUT" | "MANUAL"
  status: "PENDING" | "VERIFIED" | "REJECTED"
  submitted_at: string
}
export type ServiceHoursOverview = {
  verified_hours: number
  pending_hours: number
  badges: Array<{
    id: string
    name: string
    description: string | null
    threshold_hours: number
    awarded_at: string
    artwork_url: string | null
    celebration_pending: boolean
  }>
  milestones: Array<{
    id: string
    name: string
    description: string | null
    threshold_hours: number
    progress_percent: number
    remaining_hours: number
    award_method: "AUTOMATIC" | "MANUAL"
    artwork_url: string | null
  }>
  journey?: Array<{
    id: string
    name: string
    description: string | null
    display_order: number
    threshold_hours: number
    progress_percent: number
    remaining_hours: number
    award_method: "AUTOMATIC" | "MANUAL"
    artwork_url: string | null
    is_earned: boolean
  }>
  entries: ServiceHourEntry[]
}
export type ServiceHourRecord = {
  id: string
  hours: number
  source: "EVENT_CREDIT" | "CHECK_IN_OUT" | "MANUAL"
  status: "PENDING" | "VERIFIED" | "REJECTED"
  review_note: string | null
}
export const serviceHourKeys = {
  my: (userId: string) => ["service-hours", "my", userId] as const,
  participant: (eventId: string, registrationId: string) =>
    ["service-hours", "participant", eventId, registrationId] as const,
}
export async function getMyServiceHours(signal?: AbortSignal) {
  return (
    await authenticatedApiRequest<ApiResponse<ServiceHoursOverview>>(
      "/api/v1/me/service-hours",
      { signal }
    )
  ).data
}
export async function acknowledgeBadgeCelebration(awardId: string) {
  return (
    await authenticatedApiRequest<
      ApiResponse<{ award_id: string; seen_at: string }>
    >(
      `/api/v1/me/service-hours/awards/${encodeURIComponent(awardId)}/celebration`,
      { method: "POST" }
    )
  ).data
}
export async function getParticipantServiceHours(
  eventId: string,
  registrationId: string,
  signal?: AbortSignal
) {
  return (
    await authenticatedApiRequest<ApiResponse<ServiceHourRecord | null>>(
      `/api/v1/events/${encodeURIComponent(eventId)}/participants/${encodeURIComponent(registrationId)}/service-hours`,
      { signal }
    )
  ).data
}
export async function reviewServiceHours(
  eventId: string,
  registrationId: string,
  decision: "VERIFIED" | "REJECTED",
  note?: string
) {
  return (
    await authenticatedApiRequest<ApiResponse<ServiceHourRecord>>(
      `/api/v1/events/${encodeURIComponent(eventId)}/participants/${encodeURIComponent(registrationId)}/service-hours`,
      { method: "PATCH", body: JSON.stringify({ decision, note }) }
    )
  ).data
}
