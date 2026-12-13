import {
  authenticatedApiBlobRequest,
  authenticatedApiRequest,
} from "@/lib/api/authenticated-request"
import type { ApiResponse } from "@/lib/api/types"

export type ServiceHourEntry = {
  contribution_type?: "VOLUNTEER_PARTICIPATION"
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
  coordinator_hours?: number
  combined_hours?: number
  badges: Array<{
    id: string
    name: string
    description: string | null
    threshold_hours: number
    awarded_at: string
    artwork_url: string | null
    celebration_pending: boolean
    certificate_status?: "ISSUING" | "ISSUED" | null
    certificate_badge_name?: string | null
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
export function downloadMyBadgeCertificate(awardId: string) {
  return authenticatedApiBlobRequest(
    `/api/v1/events/certificates/badges/${encodeURIComponent(awardId)}/pdf`,
    { headers: { Accept: "application/pdf" } }
  )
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

export type ContributionInterval = { start: string; end: string }
export type ContributionDecision = "VERIFIED" | "CHANGES_REQUESTED" | "REJECTED"
export type ContributionStatus = ContributionDecision | "ASSIGNED" | "PENDING"
type ContributionContent = {
  description: string | null
  feedback: string | null
  intervals: ContributionInterval[]
  status: ContributionStatus
}
export type CoordinatorContribution = ContributionContent & {
  contribution_type: "COORDINATOR_CONTRIBUTION"
  event_id: string
  event_title: string
  manages_event?: boolean
  automatic_hours?: number | string | null
  event_ended: boolean
  event_cancelled: boolean
  user_id: string
  email: string
  version: number
  hours: number
  history: (ContributionContent & {
    created_at: string
    actor_user_id: string
    version: number
  })[]
}

function contributionPath(eventId?: string) {
  return eventId
    ? `/api/v1/events/${encodeURIComponent(eventId)}/coordinator-contributions`
    : "/api/v1/me/service-hours/contributions"
}

export async function listContributions(
  eventId: string | undefined,
  offset: number,
  signal?: AbortSignal
) {
  return (
    await authenticatedApiRequest<
      ApiResponse<{ items: CoordinatorContribution[]; has_next: boolean }>
    >(`${contributionPath(eventId)}?offset=${offset}`, { signal })
  ).data
}

export function assignContributor(
  eventId: string,
  email: string,
  managesEvent?: boolean
) {
  return authenticatedApiRequest(contributionPath(eventId), {
    method: "POST",
    body: JSON.stringify({ email, manages_event: managesEvent }),
  })
}

export function submitContribution(
  eventId: string,
  version: number,
  description: string,
  intervals: ContributionInterval[]
) {
  return authenticatedApiRequest(
    `${contributionPath()}/${encodeURIComponent(eventId)}`,
    {
      method: "PUT",
      body: JSON.stringify({ version, description, intervals }),
    }
  )
}

export function decideContribution(
  eventId: string,
  userId: string,
  version: number,
  decision: ContributionDecision,
  feedback: string
) {
  return authenticatedApiRequest(
    `${contributionPath(eventId)}/${encodeURIComponent(userId)}`,
    {
      method: "PATCH",
      body: JSON.stringify({ version, decision, feedback }),
    }
  )
}

export type EventCoordinatorOption = { id: string; name: string; email: string }

export async function getEventCoordinatorOptions(
  eventId: string,
  search: string,
  signal?: AbortSignal
) {
  const params = new URLSearchParams({ search })
  return (
    await authenticatedApiRequest<ApiResponse<EventCoordinatorOption[]>>(
      `/api/v1/events/${encodeURIComponent(eventId)}/coordinator-options?${params}`,
      { signal }
    )
  ).data
}
