import { toast } from "sonner"
import { ApiError } from "@/lib/api/http"
import type { EventField } from "@/features/events/components/event-form/event-form-types"

export function showScheduleConflict(
  error: unknown,
  navigate: (path: string) => void
) {
  if (!(error instanceof ApiError) || error.code !== "SCHEDULE_CONFLICT")
    return false
  const path = error.relatedPath
  toast.error("Schedule conflict", {
    description: error.message.replace(/^Schedule conflict\.\s*/i, ""),
    style: {
      display: "grid",
      gridTemplateColumns: "auto minmax(0, 1fr)",
      alignItems: "start",
      rowGap: "0.75rem",
      overflowWrap: "anywhere",
    },
    classNames: {
      icon: "mt-0.5",
      description: "mt-1 whitespace-pre-line text-muted-foreground",
    },
    actionButtonStyle: {
      gridColumn: 2,
      justifySelf: "start",
      margin: 0,
      minHeight: "2rem",
      height: "auto",
      padding: "0.375rem 0.75rem",
      borderRadius: "var(--radius)",
    },
    duration: 10000,
    action: path
      ? {
          label:
            path === "/dashboard/my-participation"
              ? "View my participation"
              : "View event",
          onClick: () => navigate(path),
        }
      : undefined,
  })
  return true
}

export type EventFormErrors = Partial<Record<EventField, string>>

export class EventFormFieldError extends Error {
  constructor(
    message: string,
    public readonly field: EventField
  ) {
    super(message)
    this.name = "EventFormFieldError"
  }
}

const apiFieldMap: Record<string, EventField> = {
  title: "title",
  event_type_id: "eventTypeId",
  description: "description",
  start_at: "startAt",
  end_at: "endAt",
  sessions: "schedule",
  service_hours: "serviceHours",
  registration_closes_at: "registrationClosesAt",
  timezone_name: "timezoneName",
  participation_format: "participationFormat",
  venue_name: "location",
  address: "location",
  meeting_link: "meetingLink",
  meeting_platform: "meetingLink",
  meeting_platform_name: "meetingLink",
  capacity: "capacity",
  min_age: "minAge",
  max_age: "maxAge",
  allowed_gender: "gender",
  allowance_provided: "allowance",
  allowance_amount: "allowanceAmount",
  allowance_payment_basis: "allowancePaymentBasis",
  skill_ids: "skillIds",
  focus_area_ids: "focusAreaIds",
  sdg_ids: "sdgIds",
  gnh_pillar_ids: "gnhPillarIds",
  visibility_scope: "audience",
  audience_user_ids: "audience",
  organization_ids: "audience",
  dzongkhag_ids: "audience",
  feedback_questions: "feedbackQuestions",
  banner_file_id: "bannerImage",
  banner_theme: "bannerImage",
  attachment_file_ids: "attachments",
  single_overnight_session: "schedule",
}

const fieldStep: Record<EventField, number> = {
  title: 0,
  eventTypeId: 0,
  description: 0,
  bannerImage: 0,
  attachments: 0,
  focusAreaIds: 0,
  sdgIds: 0,
  gnhPillarIds: 0,
  startAt: 1,
  endAt: 1,
  schedule: 1,
  serviceHours: 1,
  timezoneName: 1,
  participationFormat: 1,
  location: 1,
  meetingLink: 1,
  capacity: 2,
  registrationClosesAt: 2,
  ageEligibility: 2,
  minAge: 2,
  maxAge: 2,
  gender: 2,
  allowance: 2,
  allowanceAmount: 2,
  allowancePaymentBasis: 2,
  skillIds: 2,
  audience: 3,
  feedbackQuestions: 3,
}

const changeLabelField: Record<string, EventField> = {
  "Credited service hours": "serviceHours",
  "Event name": "title",
  "Event type": "eventTypeId",
  "Start date and time": "startAt",
  "End date and time": "endAt",
  "Daily schedule": "schedule",
  "Registration deadline": "registrationClosesAt",
  "Time zone": "timezoneName",
  "Participation format": "participationFormat",
  Location: "location",
  "Meeting platform": "meetingLink",
  "Other meeting platform": "meetingLink",
  "Meeting link": "meetingLink",
  "Volunteer capacity": "capacity",
  "Minimum age": "minAge",
  "Maximum age": "maxAge",
  "Gender eligibility": "gender",
  "Volunteer allowance": "allowance",
  "Allowance amount": "allowanceAmount",
  "Allowance basis": "allowancePaymentBasis",
  "Event audience": "audience",
  "Individual audience": "audience",
  "Organization / Institution audience": "audience",
  "Dzongkhag audience": "audience",
  "Feedback questionnaire": "feedbackQuestions",
}

function fieldErrorForMessage(message: string): EventFormErrors {
  const normalized = message.toLowerCase()
  if (
    normalized.startsWith(
      "these fields are locked because volunteers are registered:"
    )
  ) {
    const labels = message.slice(message.indexOf(":") + 1).split(",")
    const fields = new Set(
      labels
        .map((label) => changeLabelField[label.trim()])
        .filter((field): field is EventField => Boolean(field))
    )
    return Object.fromEntries(
      [...fields].map((field) => [
        field,
        "This field cannot be changed while volunteers are registered.",
      ])
    ) as EventFormErrors
  }

  if (normalized.includes("selected event type is unavailable"))
    return { eventTypeId: message }
  if (normalized.includes("selected skills are unavailable"))
    return { skillIds: message }
  if (normalized.includes("selected focus areas are unavailable"))
    return { focusAreaIds: message }
  if (normalized.includes("selected sdgs are unavailable"))
    return { sdgIds: message }
  if (normalized.includes("selected gnh pillars are unavailable"))
    return { gnhPillarIds: message }
  if (
    normalized.includes("selected organizations are unavailable") ||
    normalized.includes("selected dzongkhags are unavailable") ||
    normalized.includes("selected users are unavailable") ||
    normalized.includes("select at least one of your assigned audiences") ||
    normalized.includes("select at least one organization / institution")
  )
    return { audience: message }
  if (normalized.includes("event banner must be"))
    return { bannerImage: message }
  if (
    normalized.includes("event attachments must be") ||
    normalized.includes("uploaded event files are unavailable") ||
    normalized.includes("event can have only one supporting pdf")
  )
    return { attachments: message }
  if (normalized.includes("daily sessions cannot be changed"))
    return { schedule: message }
  if (
    normalized.includes("event dates must include a timezone") ||
    normalized.includes(
      "event schedule times must use the selected event time zone"
    ) ||
    normalized.includes("session times must include a time zone") ||
    normalized.includes("session times must use the selected event time zone")
  )
    return { timezoneName: message }
  if (
    normalized.includes("session must span more than one date") ||
    normalized.includes("choose either one overnight session") ||
    normalized.includes("add at least one session for this date range") ||
    normalized.includes("each daily session must start and end on one day") ||
    normalized.includes("each session must end after it starts") ||
    normalized.includes("sessions must use unique dates in date order") ||
    normalized.includes("set the event start and end before adding sessions") ||
    normalized.includes(
      "event start and end must match its first and last session"
    )
  )
    return { schedule: message }
  if (
    normalized.includes("credited hours cannot exceed") ||
    normalized.includes("credited service hours cannot exceed")
  )
    return { serviceHours: message }
  if (normalized.includes("event end must be after its start"))
    return { endAt: message }
  if (normalized.includes("minimum age cannot exceed maximum age"))
    return { maxAge: message }
  if (normalized.includes("allowance details require allowance_provided"))
    return { allowance: "Enable the allowance option or clear its details." }
  if (normalized.includes("audience selections require restricted visibility"))
    return { audience: message }
  if (normalized.includes("must not contain duplicate ids")) {
    if (normalized.includes("skill_ids")) return { skillIds: message }
    if (normalized.includes("focus_area_ids")) return { focusAreaIds: message }
    if (normalized.includes("sdg_ids")) return { sdgIds: message }
    if (normalized.includes("gnh_pillar_ids")) return { gnhPillarIds: message }
    if (normalized.includes("attachment_file_ids"))
      return { attachments: message }
    if (
      normalized.includes("organization_ids") ||
      normalized.includes("dzongkhag_ids")
    )
      return { audience: message }
  }
  if (normalized.includes("feedback question ids must be unique"))
    return { feedbackQuestions: message }
  if (normalized.includes("capacity must cover all"))
    return { capacity: message }
  if (normalized.includes("future start time")) return { startAt: message }
  if (normalized.includes("future registration deadline"))
    return { registrationClosesAt: message }
  if (normalized.includes("event schedule before submitting"))
    return { schedule: message }
  if (normalized.includes("registration deadline"))
    return { registrationClosesAt: message }
  if (normalized.includes("credited service hours"))
    return { serviceHours: message }
  if (normalized.includes("allowance amount and payment basis"))
    return {
      allowanceAmount: "Enter the allowance amount.",
      allowancePaymentBasis: "Select a payment basis.",
    }
  if (normalized.includes("allowance amount"))
    return { allowanceAmount: message }
  if (normalized.includes("allowance basis"))
    return { allowancePaymentBasis: message }
  if (normalized.includes("venue or meeting point"))
    return { location: message }
  if (normalized.includes("meeting platform and link"))
    return { meetingLink: message }
  if (normalized.includes("other meeting platform"))
    return { meetingLink: message }
  return {}
}

export function eventFormError(error: unknown): {
  fields: EventFormErrors
  step: number
} | null {
  const fields: EventFormErrors = {}
  if (error instanceof EventFormFieldError) {
    fields[error.field] = error.message
  } else if (error instanceof ApiError) {
    for (const issue of error.validationErrors) {
      const path = issue.loc.filter(
        (part): part is string => typeof part === "string"
      )
      const key = path.at(-1)
      const field = path.includes("feedback_questions")
        ? "feedbackQuestions"
        : key
          ? apiFieldMap[key]
          : undefined
      if (field) fields[field] ??= issue.msg.replace(/^Value error, /, "")
    }
  }
  if (Object.keys(fields).length === 0 && error instanceof Error)
    Object.assign(fields, fieldErrorForMessage(error.message))

  const fieldList = Object.keys(fields) as EventField[]
  if (fieldList.length === 0) return null
  return {
    fields,
    step: Math.min(...fieldList.map((field) => fieldStep[field])),
  }
}
