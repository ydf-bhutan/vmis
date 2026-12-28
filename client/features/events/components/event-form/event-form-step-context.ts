import type { Dispatch, SetStateAction } from "react"
import type { UseQueryResult } from "@tanstack/react-query"
import type {
  EventAudienceTarget,
  EventSubmissionPolicy,
} from "@/features/events/api/events-api"
import {
  getAudienceDzongkhags,
  getAudienceOrganizations,
} from "@/features/events/api/events-api"
import { useEventOptions } from "@/features/events/hooks/use-events"
import type {
  AttachmentDraft,
  EventField,
  FormValues,
} from "./event-form-types"

type FieldErrors = Partial<Record<EventField, string>>
type AudienceSearch = { organization: string; dzongkhag: string }
export type EventFormStepContext = {
  values: FormValues
  feedbackQuestionsLocked: boolean
  onQuestionEditingChange: (editing: boolean) => void
  delegatedAudience: boolean
  restrictedAudience: boolean
  dzongkhagCoordinator: boolean
  submissionPolicy?: EventSubmissionPolicy
  fieldErrors: FieldErrors
  checkingSchedule?: boolean
  scheduleUnavailable?: boolean
  update: <K extends keyof FormValues>(key: K, value: FormValues[K]) => void
  options: ReturnType<typeof useEventOptions>
  attachments: AttachmentDraft[]
  bannerImage: AttachmentDraft | null
  selectBannerImage: (file: File) => void
  clearBannerImage: () => void
  bannerImageUrl?: string
  setAttachments: Dispatch<SetStateAction<AttachmentDraft[]>>
  canUpload: boolean
  localDatePart: (value: string) => string
  localTimePart: (value: string, fallback: string) => string
  localDateString: (date: Date) => string
  firstAllowedEventDate: (timeZone: string) => Date
  search: { focus: string; sdg: string; gnh: string }
  setSearch: Dispatch<
    SetStateAction<{ focus: string; sdg: string; gnh: string }>
  >
  audienceSearch: AudienceSearch
  setAudienceSearch: Dispatch<SetStateAction<AudienceSearch>>
  organizationPage: number
  setOrganizationPage: Dispatch<SetStateAction<number>>
  selectedOrganizations: EventAudienceTarget[]
  setSelectedOrganizations: Dispatch<SetStateAction<EventAudienceTarget[]>>
  selectedDzongkhags: EventAudienceTarget[]
  setSelectedDzongkhags: Dispatch<SetStateAction<EventAudienceTarget[]>>
  toggleAudienceTarget: (
    key: "organizationIds" | "dzongkhagIds",
    row: EventAudienceTarget,
    checked: boolean
  ) => void
  organizationsQuery: UseQueryResult<
    Awaited<ReturnType<typeof getAudienceOrganizations>>,
    Error
  >
  dzongkhagsQuery: UseQueryResult<
    Awaited<ReturnType<typeof getAudienceDzongkhags>>,
    Error
  >
  countriesQuery: { isError: boolean; refetch: () => unknown }
  bhutanId: string
}
