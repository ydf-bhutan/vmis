import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import { apiRequest } from "@/lib/api/http"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import type { LocationSummary } from "@/features/locations/types"

export type EventStatus =
  | "DRAFT"
  | "PENDING_APPROVAL"
  | "OPEN"
  | "FULL"
  | "REJECTED"
  | "COMPLETED"
  | "CANCELLED"
  | "ARCHIVED"
export type EventApprovalStatus =
  "NOT_SUBMITTED" | "PENDING" | "APPROVED" | "REJECTED"

export type EventCatalogItem = { id: string; name: string }
export type EventAudienceTarget = { id: string; name: string }
export type EventAttachment = {
  id: string
  original_filename: string
  mime_type: string
  size_bytes: number | null
}
export type EventRecord = {
  id: string
  title: string
  description: string | null
  event_type_id: string
  event_type_name: string
  created_by_user_id: string
  start_at: string | null
  end_at: string | null
  registration_closes_at: string | null
  participation_format: "IN_PERSON" | "VIRTUAL" | "HYBRID"
  venue_name: string | null
  capacity: number | null
  registered_count: number
  participated_count: number
  min_age: number | null
  max_age: number | null
  allowed_gender: "ALL" | "FEMALE" | "MALE" | "OTHER"
  allowance_provided: boolean
  allowance_amount: number | string | null
  allowance_payment_basis: "FIXED_AMOUNT" | "PER_DAY" | "PER_HOUR" | null
  visibility_scope: "ALL_VOLUNTEERS" | "RESTRICTED"
  audience_organizations: EventAudienceTarget[]
  audience_dzongkhags: EventAudienceTarget[]
  status: EventStatus
  approval_status: EventApprovalStatus
  approval_comment: string | null
  published_at: string | null
  completed_at: string | null
  cancelled_at: string | null
  cancellation_reason: string | null
  archived_at: string | null
  created_at: string
  updated_at: string
  required_skills: EventCatalogItem[]
  focus_areas: EventCatalogItem[]
  sdgs: EventCatalogItem[]
  gnh_pillars: EventCatalogItem[]
  attachments: EventAttachment[]
}
export type EventInput = {
  title: string
  event_type_id: string
  description: string | null
  start_at: string | null
  end_at: string | null
  registration_closes_at: string | null
  participation_format: "IN_PERSON" | "VIRTUAL" | "HYBRID"
  venue_name: string | null
  capacity: number | null
  min_age: number | null
  max_age: number | null
  allowed_gender: "ALL" | "FEMALE" | "MALE" | "OTHER"
  allowance_provided: boolean
  allowance_amount: number | null
  allowance_payment_basis: "FIXED_AMOUNT" | "PER_DAY" | "PER_HOUR" | null
  visibility_scope: "ALL_VOLUNTEERS" | "RESTRICTED"
  organization_ids: string[]
  dzongkhag_ids: string[]
  skill_ids: string[]
  focus_area_ids: string[]
  sdg_ids: string[]
  gnh_pillar_ids: string[]
  attachment_file_ids: string[]
}
export type EventFilters = {
  page: number
  page_size: number
  search?: string
  status?: EventStatus | "ALL"
  approval_status?: EventApprovalStatus | "ALL"
  sort_by?: "start_at" | "created_at"
  sort_order?: "asc" | "desc"
}
export type EventSummary = {
  total: number
  open: number
  full: number
  awaiting_approval: number
  completed: number
  cancelled: number
}
export type EventSubmissionPolicy = {
  submission_mode: "APPROVAL_REQUIRED" | "DIRECT_PUBLISH"
}
export type EventAttendanceQrCode = {
  payload: string
  image_data_url: string
}
export type EventAttendanceQrs = {
  event_id: string
  check_in: EventAttendanceQrCode
  check_out: EventAttendanceQrCode
}
export type EventAttendanceScanResult = {
  event_id: string
  event_title: string
  action: "CHECK_IN" | "CHECK_OUT"
  attendance_status: "PRESENT"
  check_in_at: string | null
  check_out_at: string | null
}
export type EventCertificate = {
  certificate_number: string
  volunteer_name: string
  event_id: string
  event_title: string
  event_type_name: string
  event_start_at: string | null
  event_end_at: string | null
  issued_at: string
}
export type EventOpportunity = {
  id: string
  title: string
  description: string | null
  event_type_name: string
  start_at: string | null
  end_at: string | null
  registration_closes_at: string | null
  participation_format: "IN_PERSON" | "VIRTUAL" | "HYBRID"
  venue_name: string | null
  capacity: number | null
  registered_count: number
  current_user_registered: boolean
  is_saved: boolean
  audience_matches: boolean
  status: "OPEN" | "FULL" | "COMPLETED" | "ARCHIVED"
  audience_scope: "ALL_VOLUNTEERS" | "RESTRICTED"
}
export type VolunteerEventView = "ALL" | "DESIGNATED" | "SAVED"
export type VolunteerEventDetail = EventRecord & {
  current_user_registration_status: "REGISTERED" | "CANCELLED" | null
  current_user_audience_matches: boolean
  current_user_attendance_status: "NOT_MARKED" | "PRESENT" | "ABSENT" | null
  current_user_withdrawn_at: string | null
  current_user_withdrawal_reason: string | null
  current_user_feedback: EventFeedbackRecord | null
}
export type EventParticipant = {
  id: string
  event_id: string
  volunteer_user_id: string
  volunteer_name: string
  email: string
  phone: string | null
  gender: string | null
  status: "REGISTERED" | "CANCELLED"
  attendance_status: "NOT_MARKED" | "PRESENT" | "ABSENT"
  registered_at: string
  cancelled_at: string | null
  cancellation_reason: string | null
  check_in_at: string | null
  check_out_at: string | null
}
export type EventAttachmentDownload = {
  file_id: string
  download_url: string
  expires_at: string
}
export type EventReportAttachment = EventAttachment
export type EventReportRecord = {
  id: string
  event_id: string
  submitted_by_user_id: string
  event_summary: string
  results_challenges: string
  submitted_at: string
  attachments: EventReportAttachment[]
}
export type EventFeedbackRecord = {
  id: string
  event_id: string
  volunteer_user_id: string
  volunteer_name: string
  content: string
  submitted_at: string
}
export type EventMyFeedbackRecord = {
  event_id: string
  event_title: string
  event_start_at: string | null
  event_end_at: string | null
  feedback: EventFeedbackRecord | null
}
export type EventMyParticipationRecord = {
  event_id: string
  event_title: string
  event_description: string | null
  event_type_name: string
  event_start_at: string | null
  event_end_at: string | null
  venue_name: string | null
  capacity: number | null
  registered_count: number
  event_status: "OPEN" | "FULL" | "COMPLETED" | "ARCHIVED"
  attendance_status: "NOT_MARKED" | "PRESENT" | "ABSENT"
  check_in_at: string | null
  check_out_at: string | null
  feedback: EventFeedbackRecord | null
}
export type EventParticipationPeriod = "ALL" | "UPCOMING" | "COMPLETED"
export type EventCalendarRange = {
  range_start: string
  range_end: string
}
export type EventCatalogKey =
  "eventTypes" | "skills" | "focusAreas" | "sdgs" | "gnhPillars"
export type EventOptions = {
  eventTypes: EventCatalogItem[]
  skills: EventCatalogItem[]
  focusAreas: EventCatalogItem[]
  sdgs: EventCatalogItem[]
  gnhPillars: EventCatalogItem[]
  failedCatalogs: EventCatalogKey[]
}

const eventRootKey = ["events"] as const
export const eventKeys = {
  all: eventRootKey,
  list: (filters: EventFilters) => [...eventRootKey, "list", filters] as const,
  summary: [...eventRootKey, "summary"] as const,
  detail: (id: string) => [...eventRootKey, "detail", id] as const,
  report: (id: string, userId: string) =>
    [...eventRootKey, "report", id, userId] as const,
  feedback: (id: string, userId: string, page: number) =>
    [...eventRootKey, "feedback", id, userId, page] as const,
  myFeedback: (userId: string, page: number) =>
    [...eventRootKey, "my-feedback", userId, page] as const,
  myParticipation: (
    userId: string,
    period: EventParticipationPeriod,
    search: string,
    page: number,
    pageSize: number
  ) =>
    [
      ...eventRootKey,
      "my-participation",
      userId,
      period,
      search,
      page,
      pageSize,
    ] as const,
  myParticipationFeed: (
    userId: string,
    period: EventParticipationPeriod,
    search: string
  ) =>
    [...eventRootKey, "my-participation-feed", userId, period, search] as const,
  participants: (
    id: string,
    userId: string,
    page: number,
    search: string,
    attendance: string,
    registrationStatus: string
  ) =>
    [
      ...eventRootKey,
      "participants",
      id,
      userId,
      page,
      search,
      attendance,
      registrationStatus,
    ] as const,
  opportunities: (userId: string, view: VolunteerEventView, search: string) =>
    [...eventRootKey, "opportunities", userId, view, search] as const,
  volunteerDetail: (id: string, userId: string) =>
    [...eventRootKey, "volunteer-detail", id, userId] as const,
  attendanceQrs: (id: string, userId: string) =>
    [...eventRootKey, "attendance-qrs", id, userId] as const,
  calendar: (userId: string, range: EventCalendarRange) =>
    [...eventRootKey, "calendar", userId, range] as const,
  options: [...eventRootKey, "options"] as const,
  submissionPolicy: (userId: string) =>
    [...eventRootKey, "submission-policy", userId] as const,
}

function queryString(filters: EventFilters) {
  const params = new URLSearchParams({
    page: String(filters.page),
    page_size: String(filters.page_size),
    sort_by: filters.sort_by ?? "start_at",
    sort_order: filters.sort_order ?? "asc",
  })
  if (filters.search?.trim()) params.set("search", filters.search.trim())
  if (filters.status && filters.status !== "ALL")
    params.set("status", filters.status)
  if (filters.approval_status && filters.approval_status !== "ALL")
    params.set("approval_status", filters.approval_status)
  return params.toString()
}

export async function getAudienceOrganizations(
  search: string,
  page: number,
  signal?: AbortSignal
) {
  const params = new URLSearchParams({
    page: String(page),
    page_size: "20",
    include_unlocated: "true",
  })
  if (search.trim()) params.set("search", search.trim())
  return apiRequest<PaginatedApiResponse<EventAudienceTarget>>(
    `/api/v1/organizations?${params}`,
    { signal }
  )
}

export async function getAudienceDzongkhags(
  countryId: string,
  search: string,
  signal?: AbortSignal
) {
  const params = new URLSearchParams({
    country_id: countryId,
    location_type_code: "DZONGKHAG",
    page: "1",
    page_size: "100",
  })
  if (search.trim()) params.set("search", search.trim())
  return apiRequest<PaginatedApiResponse<LocationSummary>>(
    `/api/v1/locations/areas?${params}`,
    { signal }
  )
}

export async function getEvents(filters: EventFilters, signal?: AbortSignal) {
  return authenticatedApiRequest<PaginatedApiResponse<EventRecord>>(
    `/api/v1/events?${queryString(filters)}`,
    { signal }
  )
}
export async function getEventSummary(signal?: AbortSignal) {
  return (
    await authenticatedApiRequest<ApiResponse<EventSummary>>(
      "/api/v1/events/summary",
      { signal }
    )
  ).data
}
export async function getEventSubmissionPolicy(signal?: AbortSignal) {
  return (
    await authenticatedApiRequest<ApiResponse<EventSubmissionPolicy>>(
      "/api/v1/events/submission-policy",
      { signal }
    )
  ).data
}
export async function getEvent(id: string, signal?: AbortSignal) {
  return (
    await authenticatedApiRequest<ApiResponse<EventRecord>>(
      `/api/v1/events/${encodeURIComponent(id)}`,
      { signal }
    )
  ).data
}
export async function getEventCalendar(
  range: EventCalendarRange,
  signal?: AbortSignal
) {
  const params = new URLSearchParams(range)
  return (
    await authenticatedApiRequest<ApiResponse<EventRecord[]>>(
      `/api/v1/events/calendar?${params}`,
      { signal }
    )
  ).data
}
export async function getEventReport(id: string, signal?: AbortSignal) {
  return (
    await authenticatedApiRequest<ApiResponse<EventReportRecord | null>>(
      `/api/v1/events/${encodeURIComponent(id)}/report`,
      { signal }
    )
  ).data
}
export async function getEventFeedback(
  id: string,
  page: number,
  signal?: AbortSignal
) {
  return authenticatedApiRequest<PaginatedApiResponse<EventFeedbackRecord>>(
    `/api/v1/events/${encodeURIComponent(id)}/feedback?page=${page}&page_size=20`,
    { signal }
  )
}
export async function getMyEventFeedback(page: number, signal?: AbortSignal) {
  return authenticatedApiRequest<PaginatedApiResponse<EventMyFeedbackRecord>>(
    `/api/v1/events/my-feedback?page=${page}&page_size=100`,
    { signal }
  )
}
export async function getMyEventParticipation(
  period: EventParticipationPeriod,
  search: string,
  page: number,
  pageSize: number,
  signal?: AbortSignal
) {
  const params = new URLSearchParams({
    period,
    page: String(page),
    page_size: String(pageSize),
  })
  if (search.trim()) params.set("search", search.trim())
  return authenticatedApiRequest<
    PaginatedApiResponse<EventMyParticipationRecord>
  >(`/api/v1/events/my-participation?${params}`, { signal })
}
export async function submitEventFeedback(eventId: string, content: string) {
  return (
    await authenticatedApiRequest<ApiResponse<EventFeedbackRecord>>(
      `/api/v1/events/${encodeURIComponent(eventId)}/feedback/me`,
      { method: "PUT", body: JSON.stringify({ content }) }
    )
  ).data
}
export async function saveEventReport(
  id: string,
  input: {
    event_summary: string
    results_challenges: string
    attachment_file_ids: string[]
  }
) {
  return (
    await authenticatedApiRequest<ApiResponse<EventReportRecord>>(
      `/api/v1/events/${encodeURIComponent(id)}/report`,
      { method: "PUT", body: JSON.stringify(input) }
    )
  ).data
}
export async function getVolunteerOpportunities(
  search: string,
  view: VolunteerEventView,
  page: number,
  signal?: AbortSignal
) {
  const params = new URLSearchParams({
    page: String(page),
    page_size: "12",
  })
  if (search.trim()) params.set("search", search.trim())
  const path = view === "SAVED" ? "/saved" : "/opportunities"
  if (view !== "SAVED")
    params.set("audience", view === "DESIGNATED" ? "ORGANIZATION" : view)
  return authenticatedApiRequest<PaginatedApiResponse<EventOpportunity>>(
    `/api/v1/events${path}?${params}`,
    { signal }
  )
}
export async function saveVolunteerEvent(id: string) {
  return authenticatedApiRequest<ApiResponse<null>>(
    `/api/v1/events/${encodeURIComponent(id)}/saved`,
    { method: "POST" }
  )
}
export async function removeSavedVolunteerEvent(id: string) {
  return authenticatedApiRequest<ApiResponse<null>>(
    `/api/v1/events/${encodeURIComponent(id)}/saved`,
    { method: "DELETE" }
  )
}
export async function getVolunteerEventDetail(
  id: string,
  signal?: AbortSignal
) {
  return (
    await authenticatedApiRequest<ApiResponse<VolunteerEventDetail>>(
      `/api/v1/events/${encodeURIComponent(id)}/volunteer-view`,
      { signal }
    )
  ).data
}
export async function registerForEvent(id: string) {
  return (
    await authenticatedApiRequest<
      ApiResponse<{
        id: string
        event_id: string
        status: string
        registered_at: string
      }>
    >(`/api/v1/events/${encodeURIComponent(id)}/registrations`, {
      method: "POST",
    })
  ).data
}
export async function cancelMyEventRegistration(id: string, reason: string) {
  return authenticatedApiRequest<ApiResponse<null>>(
    `/api/v1/events/${encodeURIComponent(id)}/registrations/me`,
    { method: "DELETE", body: JSON.stringify({ reason }) }
  )
}
export async function getEventParticipants(
  id: string,
  page: number,
  search: string,
  attendance: string,
  registrationStatus: string,
  signal?: AbortSignal
) {
  const params = new URLSearchParams({ page: String(page), page_size: "20" })
  if (search.trim()) params.set("search", search.trim())
  if (attendance !== "ALL") params.set("attendance_status", attendance)
  if (registrationStatus !== "ALL")
    params.set("registration_status", registrationStatus)
  return authenticatedApiRequest<PaginatedApiResponse<EventParticipant>>(
    `/api/v1/events/${encodeURIComponent(id)}/participants?${params}`,
    { signal }
  )
}
export async function updateParticipantAttendance(
  eventId: string,
  registrationId: string,
  action: "CHECK_IN" | "CHECK_OUT" | "PRESENT" | "ABSENT" | "NOT_MARKED"
) {
  return (
    await authenticatedApiRequest<ApiResponse<EventParticipant>>(
      `/api/v1/events/${encodeURIComponent(eventId)}/participants/${encodeURIComponent(registrationId)}/attendance`,
      { method: "PATCH", body: JSON.stringify({ action }) }
    )
  ).data
}
export async function getEventAttendanceQrs(id: string, signal?: AbortSignal) {
  return (
    await authenticatedApiRequest<ApiResponse<EventAttendanceQrs>>(
      `/api/v1/events/${encodeURIComponent(id)}/attendance-qr`,
      { signal }
    )
  ).data
}
export async function scanEventAttendance(qrPayload: string) {
  return (
    await authenticatedApiRequest<ApiResponse<EventAttendanceScanResult>>(
      "/api/v1/events/attendance/scan",
      { method: "POST", body: JSON.stringify({ qr_payload: qrPayload }) }
    )
  ).data
}
export async function getMyEventCertificate(id: string) {
  return (
    await authenticatedApiRequest<ApiResponse<EventCertificate>>(
      `/api/v1/events/${encodeURIComponent(id)}/certificate/me`
    )
  ).data
}
export async function getEventAttachmentDownloadUrl(
  eventId: string,
  fileId: string
) {
  return (
    await authenticatedApiRequest<ApiResponse<EventAttachmentDownload>>(
      `/api/v1/events/${encodeURIComponent(eventId)}/attachments/${encodeURIComponent(fileId)}/download-url`
    )
  ).data
}
export async function getEventReportAttachmentDownloadUrl(
  eventId: string,
  fileId: string
) {
  return (
    await authenticatedApiRequest<ApiResponse<EventAttachmentDownload>>(
      `/api/v1/events/${encodeURIComponent(eventId)}/report/attachments/${encodeURIComponent(fileId)}/download-url`
    )
  ).data
}
export async function saveEventDraft(input: EventInput, id?: string) {
  return (
    await authenticatedApiRequest<ApiResponse<EventRecord>>(
      id ? `/api/v1/events/${encodeURIComponent(id)}` : "/api/v1/events",
      { method: id ? "PUT" : "POST", body: JSON.stringify(input) }
    )
  ).data
}
export async function submitEvent(id: string) {
  return (
    await authenticatedApiRequest<ApiResponse<EventRecord>>(
      `/api/v1/events/${encodeURIComponent(id)}/publish`,
      { method: "POST" }
    )
  ).data
}
export async function reviewEvent(
  id: string,
  input: { decision: "APPROVE" | "REJECT"; comment?: string }
) {
  return (
    await authenticatedApiRequest<ApiResponse<EventRecord>>(
      `/api/v1/events/${encodeURIComponent(id)}/review`,
      { method: "POST", body: JSON.stringify(input) }
    )
  ).data
}
export async function cancelEvent(id: string, reason: string) {
  return (
    await authenticatedApiRequest<ApiResponse<EventRecord>>(
      `/api/v1/events/${encodeURIComponent(id)}/cancel`,
      { method: "POST", body: JSON.stringify({ reason }) }
    )
  ).data
}
export async function completeEvent(id: string) {
  return (
    await authenticatedApiRequest<ApiResponse<EventRecord>>(
      `/api/v1/events/${encodeURIComponent(id)}/complete`,
      { method: "POST" }
    )
  ).data
}
export async function archiveEvent(id: string) {
  return (
    await authenticatedApiRequest<ApiResponse<EventRecord>>(
      `/api/v1/events/${encodeURIComponent(id)}/archive`,
      { method: "POST" }
    )
  ).data
}
export async function deleteEventDraft(id: string) {
  return authenticatedApiRequest<ApiResponse<null>>(
    `/api/v1/events/${encodeURIComponent(id)}`,
    { method: "DELETE" }
  )
}

async function listActiveOptions(
  resource: "event-types" | "skills" | "focus-areas" | "sdgs" | "gnh-pillars",
  signal?: AbortSignal
): Promise<EventCatalogItem[]> {
  const rows: EventCatalogItem[] = []
  for (let page = 1; ; page++) {
    const response = await authenticatedApiRequest<
      PaginatedApiResponse<EventCatalogItem & { is_active: boolean }>
    >(
      `/api/v1/${resource}?page=${page}&page_size=100&is_active=true&sort_by=name&sort_order=asc`,
      { signal }
    )
    rows.push(...response.data)
    if (!response.meta.has_next) return rows
  }
}
export async function getEventOptions(
  signal?: AbortSignal
): Promise<EventOptions> {
  const [eventTypes, skills, focusAreas, sdgs, gnhPillars] =
    await Promise.allSettled([
      listActiveOptions("event-types", signal),
      listActiveOptions("skills", signal),
      listActiveOptions("focus-areas", signal),
      listActiveOptions("sdgs", signal),
      listActiveOptions("gnh-pillars", signal),
    ])
  if (signal?.aborted) throw signal.reason ?? new Error("Request cancelled")

  const results = { eventTypes, skills, focusAreas, sdgs, gnhPillars }
  const failedCatalogs = (Object.keys(results) as EventCatalogKey[]).filter(
    (key) => results[key].status === "rejected"
  )
  if (failedCatalogs.length === 5) {
    throw eventTypes.status === "rejected"
      ? eventTypes.reason
      : new Error("Could not load event catalogs")
  }

  return {
    eventTypes: eventTypes.status === "fulfilled" ? eventTypes.value : [],
    skills: skills.status === "fulfilled" ? skills.value : [],
    focusAreas: focusAreas.status === "fulfilled" ? focusAreas.value : [],
    sdgs: sdgs.status === "fulfilled" ? sdgs.value : [],
    gnhPillars: gnhPillars.status === "fulfilled" ? gnhPillars.value : [],
    failedCatalogs,
  }
}
