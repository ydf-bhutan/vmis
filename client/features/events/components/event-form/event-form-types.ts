import type {
  EventAudienceTarget,
  EventInput,
  EventFeedbackQuestion,
} from "@/features/events/api/events-api"

export type FormValues = {
  title: string
  eventTypeId: string
  description: string
  startAt: string
  endAt: string
  serviceHours: string
  registrationClosesAt: string
  participationFormat: EventInput["participation_format"]
  venueName: string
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
  certificateReleaseEnabled: boolean
  timezoneName: string
  feedbackQuestions: EventFeedbackQuestion[]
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
  | "startAt"
  | "endAt"
  | "serviceHours"
  | "location"
  | "capacity"
  | "registrationClosesAt"
  | "ageEligibility"
  | "minAge"
  | "maxAge"
  | "allowanceAmount"
  | "allowancePaymentBasis"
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
