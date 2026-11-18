"use client"

import { useEffect, useMemo, useRef, useState } from "react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import {
  ArrowLeft,
  ArrowRight,
  CalendarDays,
  Check,
  Info,
  Save,
} from "lucide-react"
import { toast } from "sonner"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { FieldError } from "@/components/ui/field"
import { Skeleton } from "@/components/ui/skeleton"
import {
  EventFormAudienceStep,
  EventFormBasicsStep,
  EventFormImpactStep,
  EventFormRequirementsStep,
  EventFormScheduleStep,
} from "@/features/events/components/event-form/event-form-steps"
import type {
  AttachmentDraft,
  EventField,
  FormValues,
} from "@/features/events/components/event-form/event-form-types"
import {
  EVENT_FEEDBACK_WORD_LIMITS,
  feedbackWordCount,
} from "@/features/events/lib/event-feedback"
import {
  cleanDescription,
  countWords,
  richTextToPlainText,
} from "@/lib/description"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useCountryOptions } from "@/features/locations/hooks/use-public-locations"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import {
  eventKeys,
  getAudienceDzongkhags,
  getAudienceOrganizations,
  getEvent,
  getEventAttachmentDownloadUrl,
  saveEventDraft,
  submitEvent,
  type EventInput,
  type EventAudienceTarget,
  type EventRecord,
} from "@/features/events/api/events-api"
import {
  uploadEventPdf,
  uploadEventBannerImage,
  validateEventPdf,
} from "@/features/events/api/event-upload"
import {
  useEventOptions,
  useEventSubmissionPolicy,
} from "@/features/events/hooks/use-events"
import {
  DEFAULT_EVENT_TIME_ZONE,
  dateTimeInputInZone,
  localDateTimeToIso,
} from "@/features/events/lib/event-time"
import {
  EVENT_DESCRIPTION_WORD_LIMIT,
  EVENT_RICH_TEXT_MARKUP_LIMIT,
  EVENT_VENUE_WORD_LIMIT,
} from "@/features/events/lib/event-rich-text-limits"
import { getMeetingLinkDetails } from "@/features/events/lib/meeting-link"
const steps = [
  {
    title: "Event details",
    description: "Provide a name, description, and supporting information.",
  },
  {
    title: "Schedule & location",
    description: "Set the event times, volunteer hours and meeting point.",
  },
  {
    title: "Volunteer requirements",
    description:
      "Specify how many volunteers are needed and who can participate.",
  },
  {
    title: "Impact alignment",
    description:
      "Select the focus areas, SDGs, and GNH pillars supported by this event.",
  },
  {
    title: "Audience & publish",
    description:
      "Choose who can view this event before submitting it for approval.",
  },
]
const blank: FormValues = {
  title: "",
  eventTypeId: "",
  description: "",
  startAt: "",
  endAt: "",
  serviceHours: "",
  sessions: [],
  singleOvernightSession: false,
  sessionsUseSameSchedule: true,
  registrationClosesAt: "",
  participationFormat: "IN_PERSON",
  venueName: "",
  meetingLink: "",
  capacity: "",
  ageEnabled: false,
  minAge: "",
  maxAge: "",
  gender: "ALL",
  allowance: false,
  allowanceAmount: "",
  allowancePaymentBasis: null,
  skillIds: [],
  focusAreaIds: [],
  sdgIds: [],
  gnhPillarIds: [],
  visibleToAll: true,
  certificateReleaseEnabled: true,
  timezoneName: DEFAULT_EVENT_TIME_ZONE,
  feedbackQuestions: [],
  organizationIds: [],
  dzongkhagIds: [],
}

function localDatePart(value: string) {
  return value.slice(0, 10)
}
function localTimePart(value: string, fallback: string) {
  return value.slice(11, 16) || fallback
}
function hoursBetween(startAt: string, endAt: string, timeZone: string) {
  if (!startAt || !endAt) return ""
  const hours =
    (new Date(localDateTimeToIso(endAt, timeZone)).getTime() -
      new Date(localDateTimeToIso(startAt, timeZone)).getTime()) /
    3_600_000
  return hours > 0 ? String(Math.round(hours * 100) / 100) : ""
}
function buildSessions(
  startAt: string,
  endAt: string,
  existing: FormValues["sessions"] = [],
  timeZone = DEFAULT_EVENT_TIME_ZONE
) {
  const firstDate = localDatePart(startAt)
  const lastDate = localDatePart(endAt)
  if (!firstDate || !lastDate || firstDate >= lastDate) return []
  const existingByDate = new Map(
    existing.map((session) => [session.date, session])
  )
  const sessions: FormValues["sessions"] = []
  const endTime = localTimePart(endAt, "17:00")
  const startTime = localTimePart(startAt, "09:00")
  const current = new Date(`${firstDate}T00:00:00Z`)
  const last = new Date(`${lastDate}T00:00:00Z`)
  while (current <= last) {
    const date = current.toISOString().slice(0, 10)
    const existingSession = existingByDate.get(date)
    const sessionStart = existingSession?.startAt || `${date}T${startTime}`
    const sessionEnd = existingSession?.endAt || `${date}T${endTime}`
    sessions.push({
      date,
      startAt: sessionStart,
      endAt: sessionEnd,
      serviceHours:
        existingSession?.serviceHours ||
        hoursBetween(sessionStart, sessionEnd, timeZone),
    })
    current.setUTCDate(current.getUTCDate() + 1)
  }
  return sessions
}
function localDateString(date: Date) {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, "0")
  const day = String(date.getDate()).padStart(2, "0")
  return `${year}-${month}-${day}`
}
function firstAllowedEventDate(timeZone: string) {
  const today = dateTimeInputInZone(new Date().toISOString(), timeZone).slice(
    0,
    10
  )
  const date = new Date(`${today}T00:00:00`)
  date.setDate(date.getDate() + 1)
  return date
}
function publishedEventIsEditable(record: EventRecord, now?: number) {
  return (
    record.status === "OPEN" &&
    record.start_at !== null &&
    (now === undefined || new Date(record.start_at).getTime() > now) &&
    record.registration_closes_at !== null &&
    (now === undefined ||
      new Date(record.registration_closes_at).getTime() > now)
  )
}
function formFromRecord(record: EventRecord): FormValues {
  const timezoneName = record.timezone_name || DEFAULT_EVENT_TIME_ZONE
  const startAt = dateTimeInputInZone(record.start_at, timezoneName)
  const endAt = dateTimeInputInZone(record.end_at, timezoneName)
  const savedSessions = (record.sessions ?? []).map((session) => {
    const sessionStart = dateTimeInputInZone(session.start_at, timezoneName)
    const sessionEnd = dateTimeInputInZone(session.end_at, timezoneName)
    return {
      date: session.session_date,
      startAt: sessionStart,
      endAt: sessionEnd,
      serviceHours: String(session.service_hours),
    }
  })
  return {
    title: record.title,
    eventTypeId: record.event_type_id,
    description: record.description ?? "",
    startAt,
    endAt,
    serviceHours: record.service_hours?.toString() ?? "",
    sessions:
      savedSessions.length > 0
        ? savedSessions
        : buildSessions(startAt, endAt, [], timezoneName),
    sessionsUseSameSchedule:
      savedSessions.length < 2 ||
      savedSessions.every(
        (session) =>
          localTimePart(session.startAt, "") ===
            localTimePart(savedSessions[0]?.startAt ?? "", "") &&
          localTimePart(session.endAt, "") ===
            localTimePart(savedSessions[0]?.endAt ?? "", "") &&
          session.serviceHours === savedSessions[0]?.serviceHours
      ),
    singleOvernightSession:
      savedSessions.length === 0 &&
      Boolean(
        startAt && endAt && localDatePart(startAt) !== localDatePart(endAt)
      ),
    registrationClosesAt: dateTimeInputInZone(
      record.registration_closes_at,
      timezoneName
    ),
    participationFormat: record.participation_format,
    venueName: record.venue_name ?? "",
    meetingLink: record.meeting_link ?? "",
    capacity: record.capacity?.toString() ?? "",
    ageEnabled: record.min_age !== null || record.max_age !== null,
    minAge: record.min_age?.toString() ?? "",
    maxAge: record.max_age?.toString() ?? "",
    gender: record.allowed_gender,
    allowance: record.allowance_provided,
    allowanceAmount: record.allowance_amount?.toString() ?? "",
    allowancePaymentBasis: record.allowance_payment_basis,
    skillIds: record.required_skills.map((row) => row.id),
    focusAreaIds: record.focus_areas.map((row) => row.id),
    sdgIds: record.sdgs.map((row) => row.id),
    gnhPillarIds: record.gnh_pillars.map((row) => row.id),
    visibleToAll: record.visibility_scope === "ALL_VOLUNTEERS",
    organizationIds: record.audience_organizations.map((row) => row.id),
    dzongkhagIds: record.audience_dzongkhags.map((row) => row.id),
    certificateReleaseEnabled: record.certificate_release_enabled,
    timezoneName,
    feedbackQuestions: record.feedback_questions ?? [],
  }
}
function toInput(
  values: FormValues,
  attachmentIds: string[],
  bannerFileId: string | null
): EventInput {
  const description = cleanDescription(values.description)
  const venue = cleanDescription(values.venueName)
  const meeting = getMeetingLinkDetails(values.meetingLink)
  return {
    title: values.title.trim(),
    event_type_id: values.eventTypeId,
    description: description.text ? description.html : null,
    start_at: values.startAt
      ? localDateTimeToIso(values.startAt, values.timezoneName)
      : null,
    end_at: values.endAt
      ? localDateTimeToIso(values.endAt, values.timezoneName)
      : null,
    service_hours: values.serviceHours ? Number(values.serviceHours) : null,
    sessions: values.singleOvernightSession
      ? []
      : values.sessions.map((session) => ({
          start_at: localDateTimeToIso(session.startAt, values.timezoneName),
          end_at: localDateTimeToIso(session.endAt, values.timezoneName),
          service_hours: Number(session.serviceHours),
        })),
    single_overnight_session: values.singleOvernightSession,
    registration_closes_at: values.registrationClosesAt
      ? localDateTimeToIso(values.registrationClosesAt, values.timezoneName)
      : null,
    participation_format: values.participationFormat,
    venue_name: venue.text ? venue.html : null,
    meeting_platform:
      values.participationFormat === "IN_PERSON"
        ? null
        : (meeting?.platform ?? null),
    meeting_platform_name:
      values.participationFormat !== "IN_PERSON"
        ? (meeting?.platformName ?? null)
        : null,
    meeting_link:
      values.participationFormat === "IN_PERSON"
        ? null
        : (meeting?.url ?? null),
    capacity: values.capacity ? Number(values.capacity) : null,
    min_age: values.ageEnabled && values.minAge ? Number(values.minAge) : null,
    max_age: values.ageEnabled && values.maxAge ? Number(values.maxAge) : null,
    allowed_gender: values.gender,
    allowance_provided: values.allowance,
    allowance_amount:
      values.allowance && values.allowanceAmount
        ? Number(values.allowanceAmount)
        : null,
    allowance_payment_basis: values.allowance
      ? values.allowancePaymentBasis
      : null,
    visibility_scope: values.visibleToAll ? "ALL_VOLUNTEERS" : "RESTRICTED",
    organization_ids: values.visibleToAll ? [] : values.organizationIds,
    dzongkhag_ids: values.visibleToAll ? [] : values.dzongkhagIds,
    skill_ids: values.skillIds,
    focus_area_ids: values.focusAreaIds,
    sdg_ids: values.sdgIds,
    gnh_pillar_ids: values.gnhPillarIds,
    attachment_file_ids: attachmentIds,
    banner_file_id: bannerFileId,
    certificate_release_enabled: values.certificateReleaseEnabled,
    timezone_name: values.timezoneName,
    feedback_questions: values.feedbackQuestions,
  }
}

export function EventFormPage({
  eventId,
  initialStartDate,
}: {
  eventId?: string
  initialStartDate?: string
}) {
  return (
    <PermissionGate permissions={eventId ? "events.update" : "events.create"}>
      <EventFormContent eventId={eventId} initialStartDate={initialStartDate} />
    </PermissionGate>
  )
}

function EventFormContent({
  eventId: initialId,
  initialStartDate,
}: {
  eventId?: string
  initialStartDate?: string
}) {
  const currentUser = useCurrentUser()
  const eventQuery = useQuery({
    queryKey: eventKeys.detail(initialId ?? ""),
    queryFn: ({ signal }) => getEvent(initialId!, signal),
    enabled: Boolean(initialId),
  })
  const [clientNow, setClientNow] = useState<number>()
  useEffect(() => {
    const timer = window.setTimeout(() => setClientNow(Date.now()), 0)
    return () => window.clearTimeout(timer)
  }, [initialId])
  const publishedEditable = Boolean(
    eventQuery.data && publishedEventIsEditable(eventQuery.data, clientNow)
  )

  if (initialId && eventQuery.isPending)
    return (
      <main
        aria-busy="true"
        aria-label="Loading event form"
        className="mx-auto w-full max-w-[1050px] space-y-6 p-5"
      >
        <div className="space-y-2">
          <Skeleton className="h-8 w-64" />
          <Skeleton className="h-4 w-96 max-w-full" />
        </div>
        <div className="flex flex-wrap gap-2">
          {Array.from({ length: 5 }, (_, index) => (
            <Skeleton key={index} className="h-9 w-28" />
          ))}
        </div>
        <div className="space-y-5 rounded-xl border p-5 sm:p-6">
          <Skeleton className="h-6 w-48" />
          <Skeleton className="h-10 w-full" />
          <Skeleton className="h-32 w-full" />
          <Skeleton className="h-20 w-full" />
        </div>
        <div className="flex justify-between gap-3">
          <Skeleton className="h-10 w-28" />
          <Skeleton className="h-10 w-32" />
        </div>
      </main>
    )
  if (initialId && eventQuery.isError)
    return (
      <main className="mx-auto max-w-[1050px] p-5">
        <p role="alert">{eventQuery.error.message}</p>
        <Button
          className="mt-3"
          variant="outline"
          onClick={() => void eventQuery.refetch()}
        >
          Retry
        </Button>
      </main>
    )
  if (
    initialId &&
    eventQuery.data &&
    !new Set(["DRAFT", "REJECTED"]).has(eventQuery.data.status) &&
    !publishedEditable
  )
    return (
      <main className="mx-auto max-w-[1050px] p-5">
        <p>This event is no longer editable.</p>
        <Button
          className="mt-3"
          variant="outline"
          nativeButton={false}
          render={<Link href="/dashboard/events" />}
        >
          Back to events
        </Button>
      </main>
    )

  if (initialId && eventQuery.data?.status === "REJECTED") {
    if (currentUser.isPending)
      return (
        <main
          aria-busy="true"
          aria-label="Checking event access"
          className="mx-auto w-full max-w-[1050px] space-y-4 p-5"
        >
          <Skeleton className="h-8 w-64" />
          <Skeleton className="h-4 w-80 max-w-full" />
          <Skeleton className="h-24 w-full" />
        </main>
      )
    if (currentUser.data?.id !== eventQuery.data.created_by_user_id)
      return (
        <main className="mx-auto max-w-[1050px] p-5">
          <p>Only the event creator can revise a rejected event.</p>
          <Button
            className="mt-3"
            variant="outline"
            nativeButton={false}
            render={<Link href={`/dashboard/events/${initialId}`} />}
          >
            View event details
          </Button>
        </main>
      )
  }

  return (
    <EventFormEditor
      key={initialId ?? "new"}
      initialId={initialId}
      initialRecord={eventQuery.data}
      initialStartDate={initialStartDate}
    />
  )
}

function EventFormEditor({
  initialId,
  initialRecord,
  initialStartDate,
}: {
  initialId?: string
  initialRecord?: EventRecord
  initialStartDate?: string
}) {
  const router = useRouter()
  const queryClient = useQueryClient()
  const access = usePermissions()
  const currentUser = useCurrentUser()
  const submissionPolicy = useEventSubmissionPolicy(
    currentUser.data?.id,
    access.can("events.publish")
  )
  const options = useEventOptions()
  const liveEdit = Boolean(
    initialRecord && publishedEventIsEditable(initialRecord)
  )
  const countriesQuery = useCountryOptions(true)
  const [eventId, setEventId] = useState(initialId)
  const [values, setValues] = useState(() => {
    if (initialRecord) return formFromRecord(initialRecord)
    if (initialStartDate)
      return { ...blank, startAt: `${initialStartDate}T09:00` }
    return blank
  })
  const [attachments, setAttachments] = useState<AttachmentDraft[]>(
    () =>
      initialRecord?.attachments.map((file) => ({
        id: file.id,
        name: file.original_filename,
        size: file.size_bytes ?? 0,
      })) ?? []
  )
  const [bannerImage, setBannerImage] = useState<AttachmentDraft | null>(() =>
    initialRecord?.banner_image
      ? {
          id: initialRecord.banner_image.id,
          name: initialRecord.banner_image.original_filename,
          size: initialRecord.banner_image.size_bytes ?? 0,
        }
      : null
  )
  const bannerPreviewQuery = useQuery({
    queryKey: [
      ...eventKeys.detail(initialRecord?.id ?? "new"),
      "banner-preview",
      currentUser.data?.id ?? "signed-out",
      bannerImage?.id,
    ],
    queryFn: async () =>
      (await getEventAttachmentDownloadUrl(initialRecord!.id, bannerImage!.id!))
        .download_url,
    enabled: Boolean(initialRecord?.id && bannerImage?.id),
  })
  const [localBannerUrl, setLocalBannerUrl] = useState<string>()
  useEffect(() => {
    if (localBannerUrl) return () => URL.revokeObjectURL(localBannerUrl)
  }, [localBannerUrl])
  function selectBannerImage(file: File) {
    setLocalBannerUrl(URL.createObjectURL(file))
    setBannerImage({ name: file.name, size: file.size, file })
  }
  function clearBannerImage() {
    setLocalBannerUrl(undefined)
    setBannerImage(null)
  }
  const [step, setStep] = useState(0)
  const [error, setError] = useState("")
  const [fieldErrors, setFieldErrors] = useState<
    Partial<Record<EventField, string>>
  >({})
  const [saving, setSaving] = useState(false)
  const [search, setSearch] = useState({ focus: "", sdg: "", gnh: "" })
  const [audienceSearch, setAudienceSearch] = useState({
    organization: "",
    dzongkhag: "",
  })
  const [organizationPage, setOrganizationPage] = useState(1)
  const [selectedOrganizations, setSelectedOrganizations] = useState<
    EventAudienceTarget[]
  >(() => initialRecord?.audience_organizations ?? [])
  const [selectedDzongkhags, setSelectedDzongkhags] = useState<
    EventAudienceTarget[]
  >(() => initialRecord?.audience_dzongkhags ?? [])
  const draftFingerprint = JSON.stringify({
    values,
    attachments: attachments.map(({ name, size }) => ({ name, size })),
    bannerImage: bannerImage
      ? {
          name: bannerImage.name,
          size: bannerImage.size,
        }
      : null,
  })
  const lastSavedDraftFingerprint = useRef(draftFingerprint)
  const lastAutoSaveAttempt = useRef<string | null>(null)
  const resumeStepLoaded = useRef(!initialId)
  const autoSaveDraftRef = useRef<
    (silent: boolean) => Promise<EventRecord | null>
  >(async () => null)
  useEffect(() => {
    if (!initialId) return
    const timeout = window.setTimeout(() => {
      try {
        const storedStep = Number(
          window.localStorage.getItem(`vmis:event-draft-step:${initialId}`)
        )
        if (
          Number.isInteger(storedStep) &&
          storedStep >= 0 &&
          storedStep < steps.length
        )
          setStep(storedStep)
      } catch {
        // Draft data is server-saved; step memory is a convenience for this browser.
      }
      resumeStepLoaded.current = true
    }, 0)
    return () => window.clearTimeout(timeout)
  }, [initialId])
  useEffect(() => {
    if (!eventId || !resumeStepLoaded.current) return
    try {
      window.localStorage.setItem(
        `vmis:event-draft-step:${eventId}`,
        String(step)
      )
    } catch {
      // Continue working if browser storage is unavailable.
    }
  }, [eventId, step])
  const bhutanId =
    countriesQuery.data?.find((country) => country.iso2 === "BT")?.id ?? ""
  const audienceEnabled = step === 4 && !values.visibleToAll
  const organizationsQuery = useQuery({
    queryKey: [
      "events",
      "audience-organizations",
      audienceSearch.organization,
      organizationPage,
    ],
    queryFn: ({ signal }) =>
      getAudienceOrganizations(
        audienceSearch.organization,
        organizationPage,
        signal
      ),
    enabled: audienceEnabled,
  })
  const dzongkhagsQuery = useQuery({
    queryKey: [
      "events",
      "audience-dzongkhags",
      bhutanId,
      audienceSearch.dzongkhag,
    ],
    queryFn: ({ signal }) =>
      getAudienceDzongkhags(bhutanId, audienceSearch.dzongkhag, signal),
    enabled: audienceEnabled && Boolean(bhutanId),
  })
  const canUpload = access.can(["files.upload", "files.view_own"])

  const draftMutation = useMutation({
    mutationFn: ({ input, id }: { input: EventInput; id?: string }) =>
      saveEventDraft(input, id),
    onSuccess: async (record) => {
      setEventId(record.id)
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: eventKeys.all }),
        queryClient.setQueryData(eventKeys.detail(record.id), record),
      ])
      if (liveEdit) {
        toast.success(
          record.change_request_pending
            ? "Routine details saved. Changes affecting volunteer plans were sent for approval."
            : "Event details updated."
        )
        if (record.change_request_pending)
          router.push(`/dashboard/events/${record.id}`)
      } else if (!initialId && !eventId) {
        router.replace(`/dashboard/events/${record.id}/edit`)
      }
    },
  })
  const publishMutation = useMutation({
    mutationFn: submitEvent,
    onSuccess: async (record) => {
      await queryClient.invalidateQueries({ queryKey: eventKeys.all })
      toast.success(
        record.status === "PENDING_APPROVAL"
          ? "Event submitted for approval."
          : "Event published successfully."
      )
      router.push(`/dashboard/events?created=${encodeURIComponent(record.id)}`)
    },
  })

  function update<K extends keyof FormValues>(key: K, value: FormValues[K]) {
    setValues((current) => ({ ...current, [key]: value }))
    setError("")
    const field =
      key === "venueName"
        ? "location"
        : key === "organizationIds" ||
            key === "dzongkhagIds" ||
            key === "visibleToAll"
          ? "audience"
          : key
    setFieldErrors((current) => {
      const next = { ...current }
      if (field in next) delete next[field as EventField]
      if (key === "startAt") delete next.registrationClosesAt
      if (key === "minAge" || key === "maxAge") {
        delete next.ageEligibility
        delete next.minAge
        delete next.maxAge
      }
      if (key === "ageEnabled" && !value) {
        delete next.ageEligibility
        delete next.minAge
        delete next.maxAge
      }
      return next
    })
  }
  function toggleAudienceTarget(
    key: "organizationIds" | "dzongkhagIds",
    row: EventAudienceTarget,
    checked: boolean
  ) {
    const targetRows =
      key === "organizationIds" ? selectedOrganizations : selectedDzongkhags
    update(
      key,
      checked
        ? [...values[key], row.id]
        : values[key].filter((id) => id !== row.id)
    )
    const setRows =
      key === "organizationIds"
        ? setSelectedOrganizations
        : setSelectedDzongkhags
    setRows(
      checked
        ? [...targetRows.filter((item) => item.id !== row.id), row]
        : targetRows.filter((item) => item.id !== row.id)
    )
  }
  const attachmentSize = useMemo(
    () => attachments.reduce((total, file) => total + file.size, 0),
    [attachments]
  )
  function validateStep(target: number) {
    const errors: Partial<Record<EventField, string>> = {}
    if (target === 0) {
      if (!values.title.trim()) errors.title = "Enter an event name."
      else if (values.title.trim().length > 255)
        errors.title = "Event name must be 255 characters or fewer."
      if (!values.eventTypeId) errors.eventTypeId = "Select an event type."
      if (
        countWords(richTextToPlainText(values.description)) >
        EVENT_DESCRIPTION_WORD_LIMIT
      )
        errors.description = `Description must be ${EVENT_DESCRIPTION_WORD_LIMIT.toLocaleString()} words or fewer.`
      else if (values.description.length > EVENT_RICH_TEXT_MARKUP_LIMIT)
        errors.description = "Description formatting is too long."
      return errors
    }
    if (target === 1) {
      const firstAllowedDate = localDateString(
        firstAllowedEventDate(values.timezoneName)
      )
      if (!values.startAt || !localTimePart(values.startAt, ""))
        errors.startAt = "Select an event start date and time."
      else if (localDatePart(values.startAt) < firstAllowedDate)
        errors.startAt = "Choose a start date at least one day from today."
      if (!values.endAt || !localTimePart(values.endAt, ""))
        errors.endAt = "Select an event end date and time."
      else if (localDatePart(values.endAt) < firstAllowedDate)
        errors.endAt = "End date cannot be in the past or today."
      let startInstant: number | undefined
      let endInstant: number | undefined
      if (values.startAt) {
        try {
          startInstant = new Date(
            localDateTimeToIso(values.startAt, values.timezoneName)
          ).getTime()
        } catch (cause) {
          errors.startAt =
            cause instanceof Error
              ? cause.message
              : "Choose a valid start time."
        }
      }
      if (values.endAt) {
        try {
          endInstant = new Date(
            localDateTimeToIso(values.endAt, values.timezoneName)
          ).getTime()
        } catch (cause) {
          errors.endAt =
            cause instanceof Error ? cause.message : "Choose a valid end time."
        }
      }
      if (
        startInstant !== undefined &&
        endInstant !== undefined &&
        endInstant <= startInstant
      )
        errors.endAt = "End time must be after start time."
      const serviceHours = Number(values.serviceHours)
      if (
        !values.serviceHours ||
        !Number.isFinite(serviceHours) ||
        serviceHours <= 0
      ) {
        errors.serviceHours =
          "Enter the volunteer hours credited to each volunteer for this event."
      } else if (
        startInstant !== undefined &&
        endInstant !== undefined &&
        serviceHours > (endInstant - startInstant) / 3_600_000
      ) {
        errors.serviceHours =
          "Volunteer hours cannot exceed the scheduled event duration."
      }
      if (!values.singleOvernightSession && values.sessions.length > 0) {
        const sessionDates = values.sessions.map((session) => session.date)
        const datesAreUniqueAndSorted = sessionDates.every(
          (date, index) => index === 0 || sessionDates[index - 1] < date
        )
        if (!datesAreUniqueAndSorted)
          errors.endAt = "Choose a different date for each session."
        if (
          values.sessions[0]?.startAt !== values.startAt ||
          values.sessions[values.sessions.length - 1]?.endAt !== values.endAt
        )
          errors.endAt = "Event dates must match the first and last session."
        const invalidSession = values.sessions.some((session) => {
          const hours = Number(session.serviceHours)
          try {
            const sessionStart = new Date(
              localDateTimeToIso(session.startAt, values.timezoneName)
            ).getTime()
            const sessionEnd = new Date(
              localDateTimeToIso(session.endAt, values.timezoneName)
            ).getTime()
            return (
              !Number.isFinite(hours) ||
              hours <= 0 ||
              session.startAt.slice(0, 10) !== session.date ||
              session.endAt.slice(0, 10) !== session.date ||
              sessionEnd <= sessionStart ||
              hours > (sessionEnd - sessionStart) / 3_600_000
            )
          } catch {
            return true
          }
        })
        if (invalidSession)
          errors.serviceHours =
            "Check each day’s start time, end time, and credited volunteer hours."
      }
      const venueText = cleanDescription(values.venueName).text
      if (values.participationFormat !== "VIRTUAL" && !venueText)
        errors.location = "Enter a venue or meeting point."
      else if (
        countWords(richTextToPlainText(values.venueName)) >
        EVENT_VENUE_WORD_LIMIT
      )
        errors.location = `Venue name must be ${EVENT_VENUE_WORD_LIMIT} words or fewer.`
      else if (values.venueName.length > EVENT_RICH_TEXT_MARKUP_LIMIT)
        errors.location = "Venue formatting is too long."
      if (values.participationFormat !== "IN_PERSON") {
        if (!getMeetingLinkDetails(values.meetingLink))
          errors.meetingLink =
            "We couldn't find a video call link. Paste the full invitation or check the link."
      }
      return errors
    }
    if (target === 2) {
      const capacity = Number(values.capacity)
      if (!Number.isInteger(capacity) || capacity < 1 || capacity > 50000)
        errors.capacity = "Enter a volunteer capacity from 1 to 50,000."
      if (
        !values.registrationClosesAt ||
        !localTimePart(values.registrationClosesAt, "")
      )
        errors.registrationClosesAt = "Select a registration deadline."
      else if (values.startAt) {
        try {
          if (
            new Date(
              localDateTimeToIso(
                values.registrationClosesAt,
                values.timezoneName
              )
            ).getTime() >
            new Date(
              localDateTimeToIso(values.startAt, values.timezoneName)
            ).getTime()
          )
            errors.registrationClosesAt =
              "Registration deadline must be on or before the event start."
        } catch (cause) {
          errors.registrationClosesAt =
            cause instanceof Error ? cause.message : "Choose a valid deadline."
        }
      }
      if (values.ageEnabled && !values.minAge && !values.maxAge) {
        errors.ageEligibility = "Enter a minimum age or a maximum age."
      } else if (
        values.ageEnabled &&
        values.minAge &&
        values.maxAge &&
        Number(values.minAge) > Number(values.maxAge)
      ) {
        errors.maxAge = "Maximum age must be at least the minimum age."
      }
      if (values.allowance) {
        if (
          !/^\d{1,8}(\.\d{1,2})?$/.test(values.allowanceAmount) ||
          Number(values.allowanceAmount) <= 0
        )
          errors.allowanceAmount =
            "Enter an allowance amount greater than zero with up to two decimal places."
        if (!values.allowancePaymentBasis)
          errors.allowancePaymentBasis = "Select a payment basis."
      }
      return errors
    }
    if (target === 4) {
      if (
        !values.visibleToAll &&
        !values.organizationIds.length &&
        !values.dzongkhagIds.length
      )
        errors.audience =
          "Select at least one Organization / Institution or Dzongkhag."
      for (const [index, question] of values.feedbackQuestions.entries()) {
        if (!question.prompt.trim()) {
          errors.feedbackQuestions = `Enter the text for question ${index + 1}.`
          break
        }
        if (
          feedbackWordCount(question.prompt) >
          EVENT_FEEDBACK_WORD_LIMITS.questionPrompt
        ) {
          errors.feedbackQuestions = `Keep question ${index + 1} within 30 words.`
          break
        }
        if (
          (question.response_type === "SINGLE_CHOICE" ||
            question.response_type === "MULTIPLE_CHOICE") &&
          new Set(
            question.options.map((option) => option.trim()).filter(Boolean)
          ).size < 2
        ) {
          errors.feedbackQuestions = `Add at least two unique options to question ${index + 1}.`
          break
        }
        if (
          question.options.some(
            (option) =>
              feedbackWordCount(option) >
              EVENT_FEEDBACK_WORD_LIMITS.choiceOption
          )
        ) {
          errors.feedbackQuestions = `Keep each answer choice to 20 words or fewer in question ${index + 1}.`
          break
        }
      }
    }
    return errors
  }

  function canNavigateToStep(target: number) {
    if (target <= step) return true
    for (let previous = 0; previous < target; previous += 1) {
      if (Object.keys(validateStep(previous)).length > 0) return false
    }
    return true
  }

  async function navigateToStep(target: number) {
    if (target > step) {
      for (let previous = 0; previous < target; previous += 1) {
        const errors = validateStep(previous)
        if (Object.keys(errors).length > 0) {
          setStep(previous)
          setFieldErrors(errors)
          setError("")
          return
        }
      }
    }
    if (!liveEdit && !(await saveDraft({ silent: true }))) return
    setStep(target)
    setFieldErrors({})
    setError("")
  }

  async function saveDraft({ silent = false }: { silent?: boolean } = {}) {
    if (saving) return null
    const firstStepErrors = validateStep(0)
    if (Object.keys(firstStepErrors).length > 0) {
      setStep(0)
      setFieldErrors(firstStepErrors)
      setError("")
      return null
    }
    const submittedFingerprint = draftFingerprint
    if (silent) lastAutoSaveAttempt.current = submittedFingerprint
    setFieldErrors({})
    setSaving(true)
    setError("")
    try {
      const fileIds: string[] = []
      for (const attachment of attachments) {
        if (attachment.id) {
          fileIds.push(attachment.id)
          continue
        }
        if (!attachment.file) continue
        const id = await uploadEventPdf(attachment.file)
        fileIds.push(id)
        setAttachments((current) =>
          current.map((item) =>
            item.file === attachment.file
              ? { ...item, id, file: undefined }
              : item
          )
        )
      }
      let bannerFileId = bannerImage?.id ?? null
      if (bannerImage?.file) {
        bannerFileId = await uploadEventBannerImage(bannerImage.file)
        setBannerImage({
          id: bannerFileId,
          name: bannerImage.name,
          size: bannerImage.size,
        })
      }
      const record = await draftMutation.mutateAsync({
        input: toInput(values, fileIds, bannerFileId),
        id: eventId,
      })
      lastSavedDraftFingerprint.current = submittedFingerprint
      return record
    } catch (cause) {
      const message =
        cause instanceof Error
          ? cause.message
          : "Could not save the event draft."
      setError(message)
      if (!silent) toast.error(message)
      return null
    } finally {
      setSaving(false)
    }
  }
  useEffect(() => {
    autoSaveDraftRef.current = (silent) => saveDraft({ silent })
  })
  useEffect(() => {
    if (
      liveEdit ||
      !values.title.trim() ||
      !values.eventTypeId ||
      draftFingerprint === lastSavedDraftFingerprint.current ||
      draftFingerprint === lastAutoSaveAttempt.current
    )
      return
    const timeout = window.setTimeout(() => {
      void autoSaveDraftRef.current(true)
    }, 900)
    return () => window.clearTimeout(timeout)
  }, [draftFingerprint, liveEdit, saving, values.eventTypeId, values.title])

  async function leaveEditor() {
    if (liveEdit) {
      router.push("/dashboard/events")
      return
    }
    const saved = await saveDraft({ silent: true })
    if (saved) router.push("/dashboard/events")
  }

  async function continueStep() {
    const validation = validateStep(step)
    if (Object.keys(validation).length > 0) {
      setFieldErrors(validation)
      setError("")
      return
    }
    setError("")
    setFieldErrors({})
    if (!liveEdit && !(await saveDraft({ silent: true }))) return
    setStep((current) => Math.min(steps.length - 1, current + 1))
  }
  async function publish() {
    for (const invalidStep of [0, 1, 2, 4]) {
      const errors = validateStep(invalidStep)
      if (Object.keys(errors).length > 0) {
        setFieldErrors(errors)
        setError("")
        setStep(invalidStep)
        return
      }
    }
    const saved = await saveDraft()
    if (saved) publishMutation.mutate(saved.id)
  }
  async function savePublishedChanges() {
    for (const invalidStep of [0, 1, 2, 4]) {
      const errors = validateStep(invalidStep)
      if (Object.keys(errors).length > 0) {
        setFieldErrors(errors)
        setError("")
        setStep(invalidStep)
        return
      }
    }
    await saveDraft()
  }
  function addFiles(files: FileList | null) {
    if (!files?.length) return
    const next = [...attachments]
    for (const file of Array.from(files)) {
      const validation = validateEventPdf(file)
      if (validation) {
        setError(validation)
        continue
      }
      if (next.length >= 10) {
        setError("You can attach up to 10 PDF files.")
        break
      }
      if (
        next.some((item) => item.name === file.name && item.size === file.size)
      )
        continue
      next.push({ name: file.name, size: file.size, file })
    }
    setAttachments(next)
  }
  const stepContext = {
    values,
    feedbackQuestionsLocked: initialRecord?.feedback_questions_locked ?? false,
    fieldErrors,
    update,
    options,
    addFiles,
    attachments,
    bannerImage,
    setBannerImage,
    selectBannerImage,
    clearBannerImage,
    bannerImageUrl: bannerImage
      ? (localBannerUrl ?? bannerPreviewQuery.data)
      : undefined,
    setAttachments,
    attachmentSize,
    canUpload,
    localDatePart,
    localTimePart,
    localDateString,
    firstAllowedEventDate,
    search,
    setSearch,
    audienceSearch,
    setAudienceSearch,
    organizationPage,
    setOrganizationPage,
    selectedOrganizations,
    selectedDzongkhags,
    toggleAudienceTarget,
    organizationsQuery,
    dzongkhagsQuery,
    countriesQuery,
    bhutanId,
  }

  return (
    <main className="mx-auto w-full max-w-[1050px] p-5 sm:p-7 lg:p-10">
      <Button
        variant="outline"
        type="button"
        disabled={
          saving || draftMutation.isPending || publishMutation.isPending
        }
        onClick={() => void leaveEditor()}
        className="mb-5 gap-2 bg-card"
      >
        <ArrowLeft className="size-4" /> Back
      </Button>
      <div className="mb-6">
        <PageTitle icon={CalendarDays}>
          {initialRecord?.status === "REJECTED"
            ? "Revise event"
            : eventId
              ? "Edit event"
              : "Create event"}
        </PageTitle>
        <p className="mt-1 text-sm text-muted-foreground">
          {initialRecord?.status === "REJECTED"
            ? "Review the rejection reason, update the event, and resubmit it for approval."
            : liveEdit
              ? "Update routine details directly. Changes affecting volunteer plans will be sent for approval."
              : "Enter the event details below."}
        </p>
      </div>
      {initialRecord?.status === "REJECTED" && (
        <Alert variant="destructive" className="mb-4">
          <Info aria-hidden="true" />
          <AlertTitle>Event rejected</AlertTitle>
          <AlertDescription className="whitespace-pre-wrap">
            {initialRecord.approval_comment?.trim() ||
              "No rejection reason was recorded."}
          </AlertDescription>
        </Alert>
      )}
      <div className="mb-4 rounded-lg border bg-muted/20 px-2 py-2.5 sm:px-5">
        <nav aria-label="Event creation steps" className="overflow-x-auto">
          <ol className="flex min-w-[760px] items-start px-1 sm:min-w-0 sm:px-0">
            {steps.flatMap((item, index) => {
              const active = index === step
              const completed =
                index < step && Object.keys(validateStep(index)).length === 0
              const unlocked = canNavigateToStep(index)
              const result = [
                <li key={`step-${index}`} className="flex-none">
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    disabled={!unlocked || saving || draftMutation.isPending}
                    aria-current={active ? "step" : undefined}
                    onClick={() => navigateToStep(index)}
                    className="flex h-auto w-auto min-w-0 flex-col gap-1.5 px-1 py-0 whitespace-nowrap hover:bg-transparent disabled:opacity-100"
                  >
                    <span
                      aria-hidden="true"
                      className={`grid size-5 shrink-0 place-items-center rounded-full border-2 bg-background ${active || completed ? "border-primary" : "border-muted-foreground/70"}`}
                    >
                      {completed && (
                        <Check
                          className="size-3.5 text-primary"
                          strokeWidth={2.5}
                        />
                      )}
                    </span>
                    <span
                      className={`text-center text-xs leading-tight sm:text-sm ${active || completed ? "font-medium text-primary" : "text-muted-foreground"}`}
                    >
                      {item.title}
                    </span>
                  </Button>
                </li>,
              ]
              if (index < steps.length - 1) {
                result.push(
                  <li
                    key={`connector-${index}`}
                    aria-hidden="true"
                    className="flex min-w-6 flex-1 justify-center"
                  >
                    <span
                      className={`mt-[9px] h-1 w-12 shrink-0 rounded-full ${completed ? "bg-primary" : "bg-muted-foreground/20"}`}
                    />
                  </li>
                )
              }
              return result
            })}
          </ol>
        </nav>
      </div>
      <section>
        <div className="mb-5 flex items-start gap-2 rounded-lg border bg-card px-3 py-2.5">
          <Info className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
          <div>
            <p className="text-sm font-medium">{steps[step].title}</p>
            <p className="text-xs text-muted-foreground">
              {steps[step].description}
            </p>
          </div>
        </div>

        {step === 0 && <EventFormBasicsStep context={stepContext} />}

        {step === 1 && <EventFormScheduleStep context={stepContext} />}

        {step === 2 && <EventFormRequirementsStep context={stepContext} />}

        {step === 3 && <EventFormImpactStep context={stepContext} />}

        {step === 4 && <EventFormAudienceStep context={stepContext} />}

        {(error ||
          draftMutation.isError ||
          publishMutation.isError ||
          (step === 4 && submissionPolicy.isError)) && (
          <FieldError className="mt-4">
            {error ||
              draftMutation.error?.message ||
              publishMutation.error?.message ||
              submissionPolicy.error?.message}
          </FieldError>
        )}
        <div className="mt-6 flex flex-wrap items-center justify-between gap-3 border-t pt-5">
          {liveEdit ? (
            <Button
              type="button"
              variant="outline"
              disabled={
                saving || draftMutation.isPending || publishMutation.isPending
              }
              onClick={() => void savePublishedChanges()}
              loading={draftMutation.isPending}
              className="gap-2"
            >
              <Save className="size-4" />
              Save changes
            </Button>
          ) : (
            <Button
              type="button"
              variant="outline"
              disabled={
                saving || draftMutation.isPending || publishMutation.isPending
              }
              onClick={() => void saveDraft()}
              className="gap-2"
            >
              <Save className="size-4" />
              {initialRecord?.status === "REJECTED"
                ? "Save changes"
                : "Save as draft"}
            </Button>
          )}
          <div className="ml-auto flex flex-wrap justify-end gap-2">
            <Button
              type="button"
              variant="outline"
              disabled={
                step === 0 ||
                saving ||
                draftMutation.isPending ||
                publishMutation.isPending
              }
              onClick={() => {
                void navigateToStep(Math.max(0, step - 1))
              }}
            >
              <ArrowLeft className="size-4" />
              Previous
            </Button>
            {step < steps.length - 1 ? (
              <Button
                type="button"
                disabled={saving || options.isPending}
                onClick={() => void continueStep()}
                className="gap-2"
              >
                Continue
                <ArrowRight className="size-4" />
              </Button>
            ) : !liveEdit ? (
              <Button
                type="button"
                disabled={
                  (!liveEdit && !access.can("events.publish")) ||
                  saving ||
                  draftMutation.isPending ||
                  publishMutation.isPending ||
                  (!liveEdit && submissionPolicy.isPending) ||
                  (!liveEdit && submissionPolicy.isError)
                }
                onClick={() => void publish()}
                loading={publishMutation.isPending}
                className="gap-2"
              >
                {submissionPolicy.data?.submission_mode === "APPROVAL_REQUIRED"
                  ? "Submit for approval"
                  : "Publish event"}
                <ArrowRight className="size-4" />
              </Button>
            ) : null}
          </div>
        </div>
        {!liveEdit &&
          !access.can("events.publish") &&
          step === steps.length - 1 && (
            <p className="mt-2 text-right text-xs text-muted-foreground">
              You can save this event, but need events.publish permission to
              submit it.
            </p>
          )}
      </section>
    </main>
  )
}
