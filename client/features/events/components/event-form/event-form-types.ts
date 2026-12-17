import type { EventBannerTheme } from "@/features/events/lib/default-banners"
import type {
  EventAudienceTarget,
  EventInput,
  EventFeedbackQuestion,
} from "@/features/events/api/events-api"

export type ScheduleSessionForm = {
  date: string
  startAt: string
  endAt: string
  serviceHours: string
}

export type FormValues = {
  title: string
  eventTypeId: string
  description: string
  startAt: string
  endAt: string
  serviceHours: string
  sessions: ScheduleSessionForm[]
  singleOvernightSession: boolean
  sessionsUseSameSchedule: boolean
  registrationClosesAt: string
  participationFormat: EventInput["participation_format"]
  venueName: string
  meetingLink: string
  capacity: string
  ageEnabled: boolean
  minAge: string
  maxAge: string
  gender: EventInput["allowed_gender"]
  allowance: boolean
  allowanceAmount: string
  allowancePaymentBasis: EventInput["allowance_payment_basis"]
  skillIds: string[]
  focusAreaIds: string[]
  sdgIds: string[]
  gnhPillarIds: string[]
  visibleToAll: boolean
  /** Built-in banner design; null until chosen (the title suggests one). */
  bannerTheme: EventBannerTheme | null
  timezoneName: string
  feedbackQuestions: EventFeedbackQuestion[]
  audienceUsers: EventAudienceTarget[]
  organizationIds: string[]
  dzongkhagIds: string[]
}

export type AttachmentDraft = {
  id?: string
  name: string
  size: number
  file?: File
}

export type EventField =
  | "title"
  | "eventTypeId"
  | "description"
  | "bannerImage"
  | "attachments"
  | "startAt"
  | "endAt"
  | "schedule"
  | "serviceHours"
  | "timezoneName"
  | "participationFormat"
  | "location"
  | "meetingLink"
  | "capacity"
  | "registrationClosesAt"
  | "ageEligibility"
  | "minAge"
  | "maxAge"
  | "gender"
  | "allowance"
  | "allowanceAmount"
  | "allowancePaymentBasis"
  | "skillIds"
  | "focusAreaIds"
  | "sdgIds"
  | "gnhPillarIds"
  | "audience"
  | "feedbackQuestions"

export type EventFormUpdate = <K extends keyof FormValues>(
  key: K,
  value: FormValues[K]
) => void

export type EventFormAudienceToggle = (
  key: "organizationIds" | "dzongkhagIds",
  row: EventAudienceTarget,
  checked: boolean
) => void
