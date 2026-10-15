import type { Dispatch, SetStateAction } from "react"
import type { UseQueryResult } from "@tanstack/react-query"
import type { EventAudienceTarget } from "@/features/events/api/events-api"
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
  fieldErrors: FieldErrors
  update: <K extends keyof FormValues>(key: K, value: FormValues[K]) => void
  options: ReturnType<typeof useEventOptions>
  addFiles: (files: FileList | null) => void
  attachments: AttachmentDraft[]
  setAttachments: Dispatch<SetStateAction<AttachmentDraft[]>>
  attachmentSize: number
  canUpload: boolean
  localDatePart: (value: string) => string
  localTimePart: (value: string, fallback: string) => string
  localDateString: (date: Date) => string
  firstAllowedEventDate: () => Date
  toggleId: (
    key: "skillIds" | "focusAreaIds" | "sdgIds" | "gnhPillarIds",
    id: string,
    checked: boolean
  ) => void
  search: { focus: string; sdg: string; gnh: string }
  setSearch: Dispatch<
    SetStateAction<{ focus: string; sdg: string; gnh: string }>
  >
  selectedOption: (field: "focus" | "sdg" | "gnh", name: string) => boolean
  audienceSearch: AudienceSearch
  setAudienceSearch: Dispatch<SetStateAction<AudienceSearch>>
  organizationPage: number
  setOrganizationPage: Dispatch<SetStateAction<number>>
  selectedOrganizations: EventAudienceTarget[]
  selectedDzongkhags: EventAudienceTarget[]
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
