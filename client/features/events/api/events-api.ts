import type { EventBannerTheme } from "@/features/events/lib/default-banners"
import { getPublicOrganizationOptions } from "@/features/organizations/api/organizations-api"
import type { MyCertificate } from "@/features/events/api/certificates-api"
import { getUserOptions } from "@/features/users/api/users-api"
import {
  authenticatedApiBlobRequest,
  authenticatedApiRequest,
} from "@/lib/api/authenticated-request"
import { apiRequest } from "@/lib/api/http"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import type { LocationSummary } from "@/features/locations/types"
import { searchLocations } from "@/features/locations/api/locations-api"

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
export type EventParticipationFormat = "IN_PERSON" | "VIRTUAL" | "HYBRID"

export type EventCatalogItem = { id: string; name: string }
export type EventAudienceTarget = {
  id: string
  name: string
  logo_file_id?: string | null
}
export type EventAttachment = {
  id: string
  original_filename: string
  mime_type: string
  size_bytes: number | null
}
export type EventBannerImage = EventAttachment
export type EventFeedbackQuestion = {
  id: string
  prompt: string
  response_type:
    | "RATING"
    | "YES_NO"
    | "SINGLE_CHOICE"
    | "MULTIPLE_CHOICE"
    | "SHORT_TEXT"
    | "LONG_TEXT"
  required: boolean
  options: string[]
  rating_max: number
}
export type EventRecord = {
  id: string
  title: string
  description: string | null
  event_type_id: string
  event_type_name: string
  created_by_user_id: string
  can_co_manage?: boolean
  start_at: string | null
  end_at: string | null
  service_hours: number | string | null
  sessions: EventScheduleSession[]
  single_overnight_session?: boolean
  registration_closes_at: string | null
  participation_format: "IN_PERSON" | "VIRTUAL" | "HYBRID"
  venue_name: string | null
  meeting_platform: "GOOGLE_MEET" | "ZOOM" | "OTHER" | null
  meeting_platform_name: string | null
  meeting_link: string | null
  capacity: number | null
  registered_count: number
  withdrawn_count: number
  has_protected_history?: boolean | null
  participated_count: number
  absent_count: number
  attendance_review_count: number
  creator_credit_eligible?: boolean | null
  female_count?: number
  male_count?: number
  other_count?: number
  unspecified_gender_count?: number
  present_female_count?: number
  present_male_count?: number
  present_other_count?: number
  present_unspecified_gender_count?: number
  min_age: number | null
  max_age: number | null
  allowed_gender: "ALL" | "FEMALE" | "MALE" | "OTHER" | "PREFER_NOT_TO_SAY"
  allowance_provided: boolean
  allowance_amount: number | string | null
  allowance_payment_basis: "FIXED_AMOUNT" | "PER_DAY" | "PER_HOUR" | null
  visibility_scope: "ALL_VOLUNTEERS" | "RESTRICTED"
  audience_users?: EventAudienceTarget[]
  audience_organizations: EventAudienceTarget[]
  audience_dzongkhags: EventAudienceTarget[]
  status: EventStatus
  approval_status: EventApprovalStatus
  approval_comment: string | null
  change_request_pending: boolean
  /** The deadline held back after registration was closed early. */
  registration_scheduled_closes_at?: string | null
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
  banner_image?: EventBannerImage | null
  banner_theme?: string | null
  timezone_name: string
  feedback_questions?: EventFeedbackQuestion[]
  feedback_questions_locked?: boolean
}
export type EventScheduleSession = {
  id: string
  session_order: number
  session_date: string
  start_at: string
  end_at: string
  service_hours: number | string
}
export type EventScheduleSessionInput = {
  start_at: string
  end_at: string
  service_hours: number
}
export type EventChangeRequest = {
  request_id: string
  event_id: string
  submitted_by_user_id: string
  submitted_at: string
  fields: {
    label: string
    current_value: string
    proposed_value: string
  }[]
}
export type EventInput = {
  title: string
  event_type_id: string
  description: string | null
  start_at: string | null
  end_at: string | null
  service_hours: number | null
  sessions: EventScheduleSessionInput[]
  single_overnight_session: boolean
  registration_closes_at: string | null
  participation_format: "IN_PERSON" | "VIRTUAL" | "HYBRID"
  venue_name: string | null
  meeting_platform: "GOOGLE_MEET" | "ZOOM" | "OTHER" | null
  meeting_platform_name: string | null
  meeting_link: string | null
  capacity: number | null
  min_age: number | null
  max_age: number | null
  allowed_gender: "ALL" | "FEMALE" | "MALE" | "OTHER" | "PREFER_NOT_TO_SAY"
  allowance_provided: boolean
  allowance_amount: number | null
  allowance_payment_basis: "FIXED_AMOUNT" | "PER_DAY" | "PER_HOUR" | null
  visibility_scope: "ALL_VOLUNTEERS" | "RESTRICTED"
  audience_user_ids?: string[]
  organization_ids: string[]
  dzongkhag_ids: string[]
  skill_ids: string[]
  focus_area_ids: string[]
  sdg_ids: string[]
  gnh_pillar_ids: string[]
  attachment_file_ids: string[]
  banner_file_id: string | null
  banner_theme?: EventBannerTheme | null
  timezone_name: string
  feedback_questions: EventFeedbackQuestion[]
}
export type EventFilters = {
  page: number
  page_size: number
  search?: string
  status?: EventStatus | "ALL"
  approval_status?: EventApprovalStatus | "ALL"
  event_type_ids?: string[]
  focus_area_ids?: string[]
  sdg_ids?: string[]
  gnh_pillar_ids?: string[]
  participation_format?: EventParticipationFormat | "ALL"
  start_at_from?: string
  start_at_to?: string
  sort_by?: "start_at" | "created_at"
  sort_order?: "asc" | "desc"
  /** "mine" limits the list to events the user created or co-manages. */
  scope?: EventListScope
}
export type EventListScope = "all" | "mine"
export type EventSummary = {
  total: number
  open: number
  full: number
  awaiting_approval: number
  completed: number
  cancelled: number
  attendance_to_review: number
}
export type EventSubmissionPolicy = {
  submission_mode: "APPROVAL_REQUIRED" | "DIRECT_PUBLISH"
  restricted: boolean
  organizations: EventCatalogItem[]
  dzongkhags: EventCatalogItem[]
}
export type EventAttendanceQrCode = {
  payload: string
  image_data_url: string
  pdf_data_url: string
}
export type EventAttendanceQrs = {
  event_id: string
  check_in: EventAttendanceQrCode
  check_out: EventAttendanceQrCode
  sessions: {
    session_id: string
    session_date: string
    check_in: EventAttendanceQrCode
    check_out: EventAttendanceQrCode
  }[]
}
export type EventAttendanceScanResult = {
  attendance_review_required: boolean
  event_id: string
  event_title: string
  action: "CHECK_IN" | "CHECK_OUT"
  attendance_status: "NOT_MARKED" | "PRESENT" | "ABSENT"
  check_in_at: string | null
  check_out_at: string | null
  session_id: string | null
  session_date: string | null
}
export type EventAttendanceStatus = {
  attendance_review_required: boolean
  event_id: string
  event_title: string
  attendance_status: "NOT_MARKED" | "PRESENT" | "ABSENT"
  check_in_at: string | null
  check_out_at: string | null
  session_id: string | null
  session_date: string | null
}
export type EventCertificate = MyCertificate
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
  current_user_waitlisted: boolean
  is_saved: boolean
  audience_matches: boolean
  status: "OPEN" | "FULL" | "COMPLETED" | "ARCHIVED"
  audience_scope: "ALL_VOLUNTEERS" | "RESTRICTED"
  banner_image?: EventBannerImage | null
  banner_theme?: string | null
  timezone_name: string
}
export type VolunteerEventView = "ALL" | "DESIGNATED" | "SAVED"
export type VolunteerEventDetail = EventRecord & {
  participant_avatar_urls?: string[]
  current_user_registration_status:
    "REGISTERED" | "WAITLISTED" | "CANCELLED" | null
  current_user_waitlist_position: number | null
  current_user_audience_matches: boolean
  current_user_on_event_team?: boolean
  current_user_attendance_status: "NOT_MARKED" | "PRESENT" | "ABSENT" | null
  current_user_attendance_review_required: boolean
  current_user_has_certificate: boolean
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
  avatar_file_id: string | null
  avatar_url: string | null
  status: "REGISTERED" | "WAITLISTED" | "CANCELLED"
  waitlisted_at?: string | null
  /** STAFF: an administrator, coordinator or staff role taking part. */
  participation_basis?: "VOLUNTEER" | "STAFF"
  attendance_status: "NOT_MARKED" | "PRESENT" | "ABSENT"
  attendance_review_required: boolean
  registered_at: string
  cancelled_at: string | null
  cancellation_reason: string | null
  check_in_at: string | null
  check_out_at: string | null
  session_attendance: EventParticipantSessionAttendance[]
}
export type EventParticipantSessionAttendance = {
  session_id: string
  session_date: string
  session_order: number
  service_hours: number | string
  attendance_status: "NOT_MARKED" | "PRESENT" | "ABSENT"
  attendance_review_required: boolean
  check_in_at: string | null
  check_out_at: string | null
  updated_by_user_id: string | null
  review_note: string | null
}
export type EventSessionAttendanceSummary = {
  session_id: string
  registered_count: number
  present_count: number
  absent_count: number
  not_marked_count: number
  review_count: number
}
export type EventAttachmentDownload = {
  file_id: string
  download_url: string
  expires_at: string
}
export type EventReportAttachment = EventAttachment
export type ReportRevision = {
  action: "WITHDRAW"
  submitted_at: string
}
export type EventReportActivity = {
  action: "submit" | "resubmit" | "return"
  reason: string | null
  changes: { field: string; previous: string; updated: string }[] | null
  occurred_at: string
  actor_name: string | null
  actor_email: string | null
}
export type EventReportRecord = {
  can_return?: boolean
  activity?: EventReportActivity[]
  last_edited_at?: string | null
  resubmitted_at?: string | null
  revision_action?: ReportRevision["action"] | null
  is_revision?: boolean
  id: string
  event_id: string
  submitted_by_user_id: string
  event_summary: string
  results_challenges: string
  activity_partners: string
  activity_key_outcomes: string
  initiative_name: string
  initiative_objective: string
  initiative_outcome: string
  initiative_value_addition: string
  initiative_status: "" | "PLANNED" | "ONGOING" | "COMPLETED"
  initiative_ydf_alignment: string
  challenges_risks: string
  opportunities: string
  upcoming_plans: string
  testimonials: string
  media_links: string
  funds_raised: number | string
  funds_received: number | string
  expenditure: number | string
  balance: number | string
  submitted_at: string
  status: "DRAFT" | "SUBMITTED" | "RETURNED" | "APPROVED"
  workflow_stage: string
  review_comment: string | null
  attachments: EventReportAttachment[]
}
export type EventReportScope = "mine" | "all"

export type EventReportSummary = {
  total: number
  not_submitted: number
  draft: number
  submitted: number
  returned: number
}
export type EventReportListRecord = {
  can_edit: boolean
  can_open: boolean
  can_return: boolean
  report_status: EventReportRecord["status"] | "NOT_SUBMITTED"
  location: string | null
  review_comment: string | null
  report_id: string | null
  event_id: string
  event_title: string
  event_type_name: string
  event_start_at: string | null
  event_end_at: string | null
  timezone_name: string
  event_status: EventStatus
  submitted_by_user_id: string | null
  submitted_by_name: string | null
  submitted_at: string | null
}
export type EventFeedbackRecord = {
  id: string
  event_id: string
  volunteer_user_id: string
  volunteer_name: string
  content: string | null
  overall_rating: number | null
  organization_rating: number | null
  relevance_rating: number | null
  safety_rating: number | null
  custom_answers?: Record<string, unknown>
  submitted_at: string
}
export type EventFeedbackFilters = {
  search: string
  rating: string
  hasComment: boolean
  sortBy: "newest" | "oldest" | "lowest_rating" | "highest_rating"
}
export type EventFeedbackView = "summary" | "question" | "individual"
export type EventFeedbackAnswerFilters = {
  questionId: string
  search: string
  sortBy: "newest" | "oldest"
}
type EventFeedbackAnswer = { id: string; answer: string; submitted_at: string }
export type EventFeedbackRatingSummary = {
  average: number | null
  distribution: number[]
}
export type EventFeedbackQuestionSummary = {
  answered_count: number
  option_counts: Record<string, number>
  text_answers: string[]
}
export type EventFeedbackSummary = {
  total_responses: number
  ratings: Record<string, EventFeedbackRatingSummary>
  questions: Record<string, EventFeedbackQuestionSummary>
}
export type EventFeedbackSubmission = {
  overall_rating?: number
  organization_rating?: number
  relevance_rating?: number
  safety_rating?: number
  content?: string | null
  custom_answers?: Record<string, unknown>
}
export type EventMyFeedbackRecord = {
  event_id: string
  event_title: string
  event_start_at: string | null
  event_end_at: string | null
  timezone_name: string
  feedback: EventFeedbackRecord | null
}
export type EventMyParticipationRecord = {
  event_id: string
  registration_status: "REGISTERED" | "WAITLISTED"
  event_title: string
  event_description: string | null
  event_type_name: string
  event_start_at: string | null
  event_end_at: string | null
  timezone_name: string
  venue_name: string | null
  capacity: number | null
  registered_count: number
  event_status: "OPEN" | "FULL" | "COMPLETED" | "ARCHIVED"
  banner_image?: EventBannerImage | null
  banner_theme?: string | null
  attendance_status: "NOT_MARKED" | "PRESENT" | "ABSENT"
  attendance_review_required: boolean
  check_in_at: string | null
  check_out_at: string | null
  feedback: EventFeedbackRecord | null
}
export type EventParticipationPeriod = "ALL" | "UPCOMING" | "COMPLETED"
export type EventMyParticipationSummary = {
  upcoming_events: number
  attendance_days_awaiting_confirmation: number
}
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
  activeCertificatePreview: (userId: string) =>
    [...eventRootKey, "active-certificate-preview", userId] as const,
  changeRequest: (id: string, userId: string) =>
    [...eventRootKey, "change-request", id, userId] as const,
  report: (id: string, userId: string) =>
    [...eventRootKey, "report", id, userId] as const,
  reportTracker: [...eventRootKey, "reports"] as const,
  reportSummary: (userId: string, search: string, scope: EventReportScope) =>
    [...eventRootKey, "reports", userId, "summary", search, scope] as const,
  reports: (
    userId: string,
    page: number,
    search: string,
    status: string,
    scope: EventReportScope
  ) =>
    [...eventRootKey, "reports", userId, page, search, status, scope] as const,
  feedback: (
    id: string,
    userId: string,
    page: number,
    filters: EventFeedbackFilters
  ) => [...eventRootKey, "feedback", id, userId, page, filters] as const,
  feedbackSummary: (id: string, userId: string) =>
    [...eventRootKey, "feedback-summary", id, userId] as const,
  feedbackAnswers: (
    id: string,
    userId: string,
    page: number,
    filters: EventFeedbackAnswerFilters
  ) =>
    [...eventRootKey, "feedback-answers", id, userId, page, filters] as const,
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
  myParticipationSummary: (userId: string) =>
    [...eventRootKey, "my-participation-summary", userId] as const,
  participants: (
    id: string,
    userId: string,
    page: number,
    search: string,
    attendance: string,
    registrationStatus: string,
    sessionId: string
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
      sessionId,
    ] as const,
  sessionAttendanceSummary: (id: string, userId: string, sessionId: string) =>
    [
      ...eventRootKey,
      "session-attendance-summary",
      id,
      userId,
      sessionId,
    ] as const,
  sessionAttendanceAttachments: (
    id: string,
    userId: string,
    sessionId: string
  ) =>
    [
      ...eventRootKey,
      "session-attendance-attachments",
      id,
      userId,
      sessionId,
    ] as const,
  participant: (id: string, userId: string, registrationId: string) =>
    [...eventRootKey, "participant", id, userId, registrationId] as const,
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
  settings: (userId: string) => [...eventRootKey, "settings", userId] as const,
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
  filters.event_type_ids?.forEach((id) => params.append("event_type_ids", id))
  filters.focus_area_ids?.forEach((id) => params.append("focus_area_ids", id))
  filters.sdg_ids?.forEach((id) => params.append("sdg_ids", id))
  filters.gnh_pillar_ids?.forEach((id) => params.append("gnh_pillar_ids", id))
  if (filters.participation_format && filters.participation_format !== "ALL")
    params.set("participation_format", filters.participation_format)
  if (filters.start_at_from) params.set("start_at_from", filters.start_at_from)
  if (filters.start_at_to) params.set("start_at_to", filters.start_at_to)
  if (filters.scope === "mine") params.set("scope", "mine")
  return params.toString()
}

export const getAudienceOrganizations = getPublicOrganizationOptions

export async function searchAudienceUsers(
  search: string,
  signal?: AbortSignal
) {
  const result = await getUserOptions(search, 1, signal, { activeOnly: true })
  return result.data
}

export async function getAudienceDzongkhags(
  countryId: string,
  search: string,
  signal?: AbortSignal
) {
  if (!search.trim()) {
    const params = new URLSearchParams({
      country_id: countryId,
      location_type_code: "DZONGKHAG",
      page: "1",
      page_size: "100",
    })
    return apiRequest<PaginatedApiResponse<LocationSummary>>(
      `/api/v1/locations/areas?${params}`,
      { signal }
    )
  }

  const data = await searchLocations(
    {
      country_id: countryId,
      location_type_code: "DZONGKHAG",
      q: search.trim(),
      limit: 100,
    },
    signal
  )
  return { data }
}

export async function getEvents(filters: EventFilters, signal?: AbortSignal) {
  return authenticatedApiRequest<PaginatedApiResponse<EventRecord>>(
    `/api/v1/events?${queryString(filters)}`,
    { signal }
  )
}
export async function getEventSummary(
  signal?: AbortSignal,
  scope: EventListScope = "all"
) {
  return (
    await authenticatedApiRequest<ApiResponse<EventSummary>>(
      scope === "mine"
        ? "/api/v1/events/summary?scope=mine"
        : "/api/v1/events/summary",
      { signal }
    )
  ).data
}
type ScheduleWindow = { start_at: string; end_at: string }

export async function checkEventSchedule(
  schedule: ScheduleWindow & { event_id?: string; sessions: ScheduleWindow[] },
  signal: AbortSignal
) {
  return (
    await authenticatedApiRequest<ApiResponse<boolean>>(
      "/api/v1/events/schedule-check",
      { method: "POST", body: JSON.stringify(schedule), signal }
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
export function getActiveCertificatePreview(signal?: AbortSignal) {
  return authenticatedApiBlobRequest(
    "/api/v1/events/certificate-templates/active/preview/pdf",
    { signal, headers: { Accept: "application/pdf" } }
  )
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
export async function getEventReportSummary(
  search: string,
  scope: EventReportScope,
  signal?: AbortSignal
) {
  const params = new URLSearchParams()
  if (search.trim()) params.set("search", search.trim())
  params.set("scope", scope)
  return (
    await authenticatedApiRequest<ApiResponse<EventReportSummary>>(
      `/api/v1/events/reports/summary?${params}`,
      { signal }
    )
  ).data
}
export async function getEventReports(
  page: number,
  search: string,
  status: string,
  scope: EventReportScope,
  signal?: AbortSignal
) {
  const params = new URLSearchParams({
    page: String(page),
    page_size: "20",
  })
  if (search.trim()) params.set("search", search.trim())
  if (status !== "ALL") params.set("report_status", status)
  params.set("scope", scope)
  return authenticatedApiRequest<PaginatedApiResponse<EventReportListRecord>>(
    `/api/v1/events/reports?${params}`,
    { signal }
  )
}
function eventFeedbackFilterParams(filters: EventFeedbackFilters) {
  const params = new URLSearchParams()
  if (filters.search.trim()) params.set("search", filters.search.trim())
  if (filters.rating !== "ALL") params.set("rating", filters.rating)
  if (filters.hasComment) params.set("has_comment", "true")
  if (filters.sortBy !== "newest") params.set("sort_by", filters.sortBy)
  return params
}
export async function getEventFeedback(
  id: string,
  page: number,
  filters: EventFeedbackFilters,
  signal?: AbortSignal
) {
  const params = eventFeedbackFilterParams(filters)
  params.set("page", String(page))
  params.set("page_size", "1")
  return authenticatedApiRequest<PaginatedApiResponse<EventFeedbackRecord>>(
    `/api/v1/events/${encodeURIComponent(id)}/feedback?${params.toString()}`,
    { signal }
  )
}
export async function getEventFeedbackSummary(
  id: string,
  signal?: AbortSignal
) {
  return authenticatedApiRequest<ApiResponse<EventFeedbackSummary>>(
    `/api/v1/events/${encodeURIComponent(id)}/feedback/summary`,
    { signal }
  )
}
export async function getEventFeedbackAnswers(
  id: string,
  page: number,
  filters: EventFeedbackAnswerFilters,
  signal?: AbortSignal
) {
  const params = new URLSearchParams({
    question_id: filters.questionId,
    sort_by: filters.sortBy,
    page: String(page),
    page_size: "10",
  })
  if (filters.search.trim()) params.set("search", filters.search.trim())
  return authenticatedApiRequest<PaginatedApiResponse<EventFeedbackAnswer>>(
    `/api/v1/events/${encodeURIComponent(id)}/feedback/answers?${params}`,
    { signal }
  )
}
export async function downloadEventFeedback(
  id: string,
  format: "csv" | "xlsx",
  selection:
    | { view: "individual"; filters: EventFeedbackFilters }
    | { view: "summary"; search: string }
    | { view: "question"; filters: EventFeedbackAnswerFilters }
) {
  const params =
    selection.view === "individual"
      ? eventFeedbackFilterParams(selection.filters)
      : new URLSearchParams()
  params.set("format", format)
  params.set("view", selection.view)
  if (selection.view === "question") {
    params.set("question_id", selection.filters.questionId)
    params.set("sort_by", selection.filters.sortBy)
    if (selection.filters.search.trim())
      params.set("search", selection.filters.search.trim())
  } else if (selection.view === "summary" && selection.search.trim()) {
    params.set("search", selection.search.trim())
  }
  return authenticatedApiBlobRequest(
    `/api/v1/events/${encodeURIComponent(id)}/feedback/export?${params}`
  )
}
export async function deleteAllEventFeedback(id: string) {
  return authenticatedApiRequest<ApiResponse<number>>(
    `/api/v1/events/${encodeURIComponent(id)}/feedback`,
    { method: "DELETE" }
  )
}
export async function deleteEventFeedbackResponse(
  eventId: string,
  feedbackId: string
) {
  return authenticatedApiRequest<void>(
    `/api/v1/events/${encodeURIComponent(eventId)}/feedback/${encodeURIComponent(feedbackId)}`,
    { method: "DELETE" }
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
export async function getMyEventParticipationSummary(signal?: AbortSignal) {
  return authenticatedApiRequest<ApiResponse<EventMyParticipationSummary>>(
    "/api/v1/events/my-participation/summary",
    { signal }
  )
}
export async function submitEventFeedback(
  eventId: string,
  submission: EventFeedbackSubmission
) {
  return (
    await authenticatedApiRequest<ApiResponse<EventFeedbackRecord>>(
      `/api/v1/events/${encodeURIComponent(eventId)}/feedback/me`,
      { method: "PUT", body: JSON.stringify(submission) }
    )
  ).data
}

export async function updateEventFeedbackQuestions(
  id: string,
  questions: EventFeedbackQuestion[]
) {
  const response = await authenticatedApiRequest<ApiResponse<EventRecord>>(
    `/api/v1/events/${id}/feedback-questions`,
    {
      method: "PUT",
      body: JSON.stringify({ questions }),
    }
  )
  return response.data
}
export async function updateEventServiceHours(
  id: string,
  serviceHours: number
) {
  return (
    await authenticatedApiRequest<ApiResponse<EventRecord>>(
      `/api/v1/events/${encodeURIComponent(id)}/service-hours`,
      {
        method: "PUT",
        body: JSON.stringify({ service_hours: serviceHours }),
      }
    )
  ).data
}
export async function getEventChangeRequest(id: string, signal?: AbortSignal) {
  return (
    await authenticatedApiRequest<ApiResponse<EventChangeRequest | null>>(
      `/api/v1/events/${encodeURIComponent(id)}/change-request`,
      { signal }
    )
  ).data
}
export async function reviewEventChangeRequest(
  id: string,
  input: {
    request_id: string
    decision: "APPROVE" | "REJECT"
    comment?: string
  }
) {
  return (
    await authenticatedApiRequest<ApiResponse<EventRecord>>(
      `/api/v1/events/${encodeURIComponent(id)}/change-request/review`,
      { method: "POST", body: JSON.stringify(input) }
    )
  ).data
}
export async function saveEventReport(
  id: string,
  input: {
    event_summary: string
    results_challenges: string
    activity_partners: string
    activity_key_outcomes: string
    initiative_name: string
    initiative_objective: string
    initiative_outcome: string
    initiative_value_addition: string
    initiative_status: "" | "PLANNED" | "ONGOING" | "COMPLETED"
    initiative_ydf_alignment: string
    challenges_risks: string
    opportunities: string
    upcoming_plans: string
    testimonials: string
    media_links: string
    funds_raised: number
    funds_received: number
    expenditure: number
    attachment_file_ids: string[]
    workflow_action: "SAVE_DRAFT" | "SUBMIT"
  }
) {
  return (
    await authenticatedApiRequest<ApiResponse<EventReportRecord>>(
      `/api/v1/events/${encodeURIComponent(id)}/report`,
      { method: "PUT", body: JSON.stringify(input) }
    )
  ).data
}
export async function reviseEventReport(id: string, input: ReportRevision) {
  return (
    await authenticatedApiRequest<ApiResponse<EventReportRecord>>(
      `/api/v1/events/${encodeURIComponent(id)}/report/revision`,
      { method: "POST", body: JSON.stringify(input) }
    )
  ).data
}
export async function deleteEventReportDraft(id: string) {
  await authenticatedApiRequest<void>(
    `/api/v1/events/${encodeURIComponent(id)}/report`,
    { method: "DELETE" }
  )
}
/** The saved report in the Y-VIA Word template. */
export async function downloadEventReportDocument(id: string) {
  return authenticatedApiBlobRequest(
    `/api/v1/events/${encodeURIComponent(id)}/report/export`
  )
}
export async function getVolunteerOpportunities(
  search: string,
  view: VolunteerEventView,
  page: number,
  signal?: AbortSignal,
  participationFormat = "ALL"
) {
  const params = new URLSearchParams({
    page: String(page),
    page_size: "12",
  })
  if (search.trim()) params.set("search", search.trim())
  if (participationFormat !== "ALL")
    params.set("participation_format", participationFormat)
  const path = view === "SAVED" ? "/saved" : "/opportunities"
  if (view !== "SAVED") params.set("audience", view)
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
export async function joinEventWaitlist(id: string) {
  return (
    await authenticatedApiRequest<
      ApiResponse<{
        id: string
        event_id: string
        status: "REGISTERED" | "WAITLISTED"
        registered_at: string
      }>
    >(`/api/v1/events/${encodeURIComponent(id)}/registrations/waitlist`, {
      method: "POST",
    })
  ).data
}
export async function cancelMyEventRegistration(id: string, reason?: string) {
  return authenticatedApiRequest<ApiResponse<null>>(
    `/api/v1/events/${encodeURIComponent(id)}/registrations/me`,
    { method: "DELETE", body: JSON.stringify(reason ? { reason } : {}) }
  )
}
export async function promoteEventWaitlist(
  id: string,
  selection: {
    count: number
    first_id: string
    expected_total: number
    increase_capacity?: {
      expected_capacity: number
      expected_registered: number
    }
  }
) {
  let promoted = 0
  let increase = selection.increase_capacity
  let capacity: number | null = null
  let firstId: string | null = selection.first_id
  for (let offset = 0; offset < selection.count && firstId; offset += 100) {
    try {
      const response: ApiResponse<{
        promoted_count: number
        next_id: string | null
        capacity: number | null
      }> = await authenticatedApiRequest(
        `/api/v1/events/${encodeURIComponent(id)}/waitlist/promote`,
        {
          method: "POST",
          body: JSON.stringify({
            count: Math.min(100, selection.count - offset),
            first_id: firstId,
            expected_total: selection.expected_total - offset,
            increase_capacity: increase,
          }),
        }
      )
      promoted += response.data.promoted_count
      capacity = response.data.capacity
      if (increase && capacity !== null) {
        increase = {
          expected_capacity: capacity,
          expected_registered:
            increase.expected_registered + response.data.promoted_count,
        }
      }
      firstId = response.data.next_id
    } catch (error) {
      if (!offset) throw error
      throw new Error(
        `Earlier batches registered ${promoted} volunteers. Review the refreshed queue before continuing.`,
        { cause: error }
      )
    }
  }
  return { promoted_count: promoted, capacity }
}

export async function getEventParticipants(
  id: string,
  page: number,
  search: string,
  attendance: string,
  registrationStatus: string,
  sessionId: string,
  signal?: AbortSignal
) {
  const params = new URLSearchParams({ page: String(page), page_size: "20" })
  if (search.trim()) params.set("search", search.trim())
  if (attendance !== "ALL") params.set("attendance_status", attendance)
  if (registrationStatus !== "ALL")
    params.set("registration_status", registrationStatus)
  if (sessionId !== "ALL") params.set("session_id", sessionId)
  return authenticatedApiRequest<PaginatedApiResponse<EventParticipant>>(
    `/api/v1/events/${encodeURIComponent(id)}/participants?${params}`,
    { signal }
  )
}
export type EventAttendanceExportFilters = {
  search: string
  attendance: string
  registrationStatus: string
  sessionId: string | null
}
export async function exportEventParticipants(
  eventId: string,
  filters: EventAttendanceExportFilters,
  format: "csv" | "xlsx"
) {
  const params = new URLSearchParams({ format })
  if (filters.search.trim()) params.set("search", filters.search.trim())
  if (filters.attendance !== "ALL")
    params.set("attendance_status", filters.attendance)
  if (filters.registrationStatus !== "ALL")
    params.set("registration_status", filters.registrationStatus)
  if (filters.sessionId) params.set("session_id", filters.sessionId)
  return authenticatedApiBlobRequest(
    `/api/v1/events/${encodeURIComponent(eventId)}/participants/export?${params}`
  )
}
export async function importEventParticipantAttendance(
  eventId: string,
  sessionId: string | undefined,
  file: File
) {
  const form = new FormData()
  if (sessionId) form.set("session_id", sessionId)
  form.set("file", file)
  return (
    await authenticatedApiRequest<
      ApiResponse<{
        updated_count: number
        present_count: number
        absent_count: number
      }>
    >(
      `/api/v1/events/${encodeURIComponent(eventId)}/participants/attendance/import`,
      {
        method: "POST",
        body: form,
      }
    )
  ).data
}
export type EventSessionAttendanceAttachment = {
  file_id: string
  original_filename: string
  mime_type: string
  size_bytes: number
  uploaded_at: string
}
export async function getEventSessionAttendanceAttachments(
  eventId: string,
  sessionId: string,
  signal?: AbortSignal
) {
  return (
    await authenticatedApiRequest<
      ApiResponse<EventSessionAttendanceAttachment[]>
    >(
      `/api/v1/events/${encodeURIComponent(eventId)}/sessions/${encodeURIComponent(sessionId)}/attendance-attachments`,
      { signal }
    )
  ).data
}
export async function attachEventSessionAttendanceFile(
  eventId: string,
  sessionId: string,
  fileId: string
) {
  return (
    await authenticatedApiRequest<
      ApiResponse<EventSessionAttendanceAttachment>
    >(
      `/api/v1/events/${encodeURIComponent(eventId)}/sessions/${encodeURIComponent(sessionId)}/attendance-attachments`,
      { method: "POST", body: JSON.stringify({ file_id: fileId }) }
    )
  ).data
}
export async function removeEventSessionAttendanceFile(
  eventId: string,
  sessionId: string,
  fileId: string
) {
  return (
    await authenticatedApiRequest<ApiResponse<boolean>>(
      `/api/v1/events/${encodeURIComponent(eventId)}/sessions/${encodeURIComponent(sessionId)}/attendance-attachments/${encodeURIComponent(fileId)}`,
      { method: "DELETE" }
    )
  ).data
}
export async function getEventSessionAttendanceFileDownloadUrl(
  eventId: string,
  sessionId: string,
  fileId: string
) {
  return (
    await authenticatedApiRequest<
      ApiResponse<{ download_url: string; expires_at: string }>
    >(
      `/api/v1/events/${encodeURIComponent(eventId)}/sessions/${encodeURIComponent(sessionId)}/attendance-attachments/${encodeURIComponent(fileId)}/download-url`
    )
  ).data
}
export async function getEventSessionAttendanceSummary(
  eventId: string,
  sessionId: string,
  signal?: AbortSignal
) {
  return (
    await authenticatedApiRequest<ApiResponse<EventSessionAttendanceSummary>>(
      `/api/v1/events/${encodeURIComponent(eventId)}/participants/attendance-summary?session_id=${encodeURIComponent(sessionId)}`,
      { signal }
    )
  ).data
}
export async function getEventParticipant(
  eventId: string,
  registrationId: string,
  signal?: AbortSignal
) {
  return (
    await authenticatedApiRequest<ApiResponse<EventParticipant>>(
      `/api/v1/events/${encodeURIComponent(eventId)}/participants/${encodeURIComponent(registrationId)}`,
      { signal }
    )
  ).data
}
export async function updateParticipantAttendance(
  eventId: string,
  registrationId: string,
  action: "CHECK_IN" | "CHECK_OUT" | "PRESENT" | "ABSENT" | "NOT_MARKED",
  sessionId?: string
) {
  return (
    await authenticatedApiRequest<ApiResponse<EventParticipant>>(
      `/api/v1/events/${encodeURIComponent(eventId)}/participants/${encodeURIComponent(registrationId)}/attendance`,
      {
        method: "PATCH",
        body: JSON.stringify({
          action,
          ...(sessionId ? { session_id: sessionId } : {}),
        }),
      }
    )
  ).data
}
export async function bulkUpdateParticipantAttendance(
  eventId: string,
  registrationIds: string[],
  action: "PRESENT" | "ABSENT",
  sessionId?: string
) {
  return (
    await authenticatedApiRequest<
      ApiResponse<{
        action: "PRESENT" | "ABSENT"
        updated_count: number
        updated_ids: string[]
      }>
    >(
      `/api/v1/events/${encodeURIComponent(eventId)}/participants/bulk-attendance`,
      {
        method: "PATCH",
        body: JSON.stringify({
          registration_ids: registrationIds,
          action,
          ...(sessionId ? { session_id: sessionId } : {}),
        }),
      }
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
export async function getMyEventAttendanceStatus(
  eventId: string,
  sessionId?: string,
  signal?: AbortSignal
) {
  const params = new URLSearchParams()
  if (sessionId) params.set("session_id", sessionId)
  const serializedParams = params.toString()
  const query = serializedParams ? `?${serializedParams}` : ""
  return (
    await authenticatedApiRequest<ApiResponse<EventAttendanceStatus>>(
      `/api/v1/events/${encodeURIComponent(eventId)}/attendance/status${query}`,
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
export async function downloadMyEventCertificate(id: string) {
  return authenticatedApiBlobRequest(
    `/api/v1/events/${encodeURIComponent(id)}/certificate/me/pdf`,
    { headers: { Accept: "application/pdf" } }
  )
}
export async function previewMyEventCertificate(id: string) {
  return authenticatedApiBlobRequest(
    `/api/v1/events/${encodeURIComponent(id)}/certificate/me/pdf?inline=true`,
    { headers: { Accept: "application/pdf" } }
  )
}
export async function getEventAttachmentDownloadUrl(
  eventId: string,
  fileId: string,
  signal?: AbortSignal
) {
  return (
    await authenticatedApiRequest<ApiResponse<EventAttachmentDownload>>(
      `/api/v1/events/${encodeURIComponent(eventId)}/attachments/${encodeURIComponent(fileId)}/download-url`,
      signal ? { signal } : undefined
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
export async function saveEventDraft(
  input: EventInput,
  id?: string,
  draftId?: string
) {
  return (
    await authenticatedApiRequest<ApiResponse<EventRecord>>(
      id ? `/api/v1/events/${encodeURIComponent(id)}` : "/api/v1/events",
      {
        method: id ? "PUT" : "POST",
        body: JSON.stringify(id ? input : { ...input, draft_id: draftId }),
      }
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
export async function unpublishEvent(id: string) {
  return (
    await authenticatedApiRequest<ApiResponse<EventRecord>>(
      `/api/v1/events/${encodeURIComponent(id)}/unpublish`,
      { method: "POST" }
    )
  ).data
}
/** Stops new registrations now; registered volunteers and the waitlist stay. */
export async function closeEventRegistration(id: string) {
  return (
    await authenticatedApiRequest<ApiResponse<EventRecord>>(
      `/api/v1/events/${encodeURIComponent(id)}/registration/close`,
      { method: "POST" }
    )
  ).data
}
/** Restores the deadline that was in force before registration closed early. */
export async function reopenEventRegistration(id: string) {
  return (
    await authenticatedApiRequest<ApiResponse<EventRecord>>(
      `/api/v1/events/${encodeURIComponent(id)}/registration/reopen`,
      { method: "POST" }
    )
  ).data
}
export type EventSettings = {
  auto_finalize_enabled: boolean
  minimum_gap_minutes: number
  auto_finalize_after_days: number
  version: number
  updated_at: string | null
}

export type EventSettingsUpdate = Pick<
  EventSettings,
  | "auto_finalize_enabled"
  | "auto_finalize_after_days"
  | "minimum_gap_minutes"
  | "version"
>

export async function getEventSettings(signal?: AbortSignal) {
  return (
    await authenticatedApiRequest<ApiResponse<EventSettings>>(
      "/api/v1/events/settings",
      { signal }
    )
  ).data
}

export async function saveEventSettings(settings: EventSettingsUpdate) {
  return (
    await authenticatedApiRequest<ApiResponse<EventSettings>>(
      "/api/v1/events/settings",
      { method: "PUT", body: JSON.stringify(settings) }
    )
  ).data
}

/** Finalizes a completed event's records (the API keeps the `archive` path). */
export async function archiveEvent(id: string) {
  return (
    await authenticatedApiRequest<ApiResponse<EventRecord>>(
      `/api/v1/events/${encodeURIComponent(id)}/archive`,
      { method: "POST" }
    )
  ).data
}

export async function deleteEvent(id: string, draftsOnly = false) {
  return authenticatedApiRequest<ApiResponse<null>>(
    `/api/v1/events/${encodeURIComponent(id)}${draftsOnly ? "?drafts_only=true" : ""}`,
    { method: "DELETE" }
  )
}

export async function getEventOptions(
  signal?: AbortSignal
): Promise<EventOptions> {
  const { data } = await authenticatedApiRequest<
    ApiResponse<{
      event_types: EventCatalogItem[]
      skills: EventCatalogItem[]
      focus_areas: EventCatalogItem[]
      sdgs: EventCatalogItem[]
      gnh_pillars: EventCatalogItem[]
    }>
  >("/api/v1/events/options", { signal })
  return {
    eventTypes: data.event_types,
    skills: data.skills,
    focusAreas: data.focus_areas,
    sdgs: data.sdgs,
    gnhPillars: data.gnh_pillars,
    failedCatalogs: [],
  }
}
