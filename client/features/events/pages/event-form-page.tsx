"use client"

import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type SetStateAction,
} from "react"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import { ApiError } from "@/lib/api/http"
import Link from "next/link"
import { useRouter } from "next/navigation"
import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query"
import { ArrowLeft, ArrowRight, CalendarDays, Info, Save } from "lucide-react"
import { toast } from "sonner"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { FormActions } from "@/components/form-actions"
import { confirmLeave } from "@/lib/leave-guard"
import { StepProgress } from "@/components/step-progress"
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
  checkEventSchedule,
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
import {
  eventFormError,
  EventFormFieldError,
} from "@/features/events/lib/event-form-errors"
import { getMeetingLinkDetails } from "@/features/events/lib/meeting-link"
import {
  isEventBannerTheme,
  suggestedBannerTheme,
} from "@/features/events/lib/default-banners"
const steps = [
  {
    title: "Details & impact",
  },
  {
    title: "Schedule & location",
  },
  {
    title: "Volunteer requirements",
  },
  {
    title: "Audience & publish",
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
  bannerTheme: null,
  timezoneName: DEFAULT_EVENT_TIME_ZONE,
  feedbackQuestions: [],
  audienceUsers: [],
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
// Publishing needs the start at least this far ahead, so volunteers can still
// see and register for a same-day event. The server enforces the same rule.
const MINIMUM_START_LEAD_MINUTES = 30

/** The earliest start a new event may have; read when validating, not rendering. */
function earliestEventStart() {
  return Date.now() + MINIMUM_START_LEAD_MINUTES * 60_000
}

function firstAllowedEventDate(timeZone: string, daysAhead = 0) {
  const today = dateTimeInputInZone(new Date().toISOString(), timeZone).slice(
    0,
    10
  )
  const date = new Date(`${today}T00:00:00`)
  date.setDate(date.getDate() + daysAhead)
  return date
}
function publishedEventIsEditable(record: EventRecord, now?: number) {
  return (
    (record.status === "OPEN" || record.status === "FULL") &&
    !record.change_request_pending &&
    record.start_at !== null &&
    (now === undefined || new Date(record.start_at).getTime() > now)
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
    meetingLink:
      record.participation_format === "HYBRID"
        ? `${record.venue_name ?? ""}<p>${record.meeting_link ?? ""}</p>`
        : (record.meeting_link ?? ""),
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
    bannerTheme: isEventBannerTheme(record.banner_theme)
      ? record.banner_theme
      : null,
    audienceUsers: record.audience_users ?? [],
    organizationIds: record.audience_organizations.map((row) => row.id),
    dzongkhagIds: record.audience_dzongkhags.map((row) => row.id),
    timezoneName,
    feedbackQuestions: record.feedback_questions ?? [],
  }
}
function hybridVenueFromDetails(details: string) {
  const hybridDocument = new DOMParser().parseFromString(
    cleanDescription(details).html,
    "text/html"
  )
  for (const link of hybridDocument.querySelectorAll("a[href]")) link.remove()
  const walker = document.createTreeWalker(
    hybridDocument.body,
    NodeFilter.SHOW_TEXT
  )
  while (walker.nextNode()) {
    const node = walker.currentNode
    node.textContent = (node.textContent ?? "").replace(
      /https?:\/\/[^\s<>"']+/gi,
      ""
    )
  }
  return cleanDescription(hybridDocument.body.innerHTML)
}

function toInput(
  values: FormValues,
  attachmentIds: string[],
  bannerFileId: string | null
): EventInput {
  const description = cleanDescription(values.description)
  const venue = cleanDescription(values.venueName)
  const safeHybridVenue = hybridVenueFromDetails(values.meetingLink)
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
    venue_name:
      values.participationFormat === "HYBRID"
        ? safeHybridVenue.text
          ? safeHybridVenue.html
          : null
        : venue.text
          ? venue.html
          : null,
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
    capacity:
      values.capacity && values.capacity !== "0"
        ? Number(values.capacity)
        : null,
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
    audience_user_ids: values.visibleToAll
      ? []
      : values.audienceUsers.map((user) => user.id),
    organization_ids: values.visibleToAll ? [] : values.organizationIds,
    dzongkhag_ids: values.visibleToAll ? [] : values.dzongkhagIds,
    skill_ids: values.skillIds,
    focus_area_ids: values.focusAreaIds,
    sdg_ids: values.sdgIds,
    gnh_pillar_ids: values.gnhPillarIds,
    attachment_file_ids: attachmentIds,
    banner_file_id: bannerFileId,
    // Pin the design on save so renaming the event never changes its banner.
    banner_theme: values.bannerTheme ?? suggestedBannerTheme(values.title).name,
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
  if (initialId && eventQuery.isError && !eventQuery.data)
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

type EditorState = {
  values: FormValues
  attachments: AttachmentDraft[]
  bannerImage: AttachmentDraft | null
  selectedOrganizations: EventAudienceTarget[]
  selectedDzongkhags: EventAudienceTarget[]
}

function fingerprintDraft({
  values,
  attachments,
  bannerImage,
}: Pick<EditorState, "values" | "attachments" | "bannerImage">) {
  return JSON.stringify({
    values,
    attachments: attachments.map(({ name, size }) => ({ name, size })),
    bannerImage: bannerImage
      ? { name: bannerImage.name, size: bannerImage.size }
      : null,
  })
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
    access.can("events.create") ||
      access.can("events.update") ||
      access.can("events.publish")
  )
  const options = useEventOptions()
  const liveEdit = Boolean(
    initialRecord && publishedEventIsEditable(initialRecord)
  )
  const firstScheduleDate = (timeZone: string) =>
    firstAllowedEventDate(timeZone)
  const countriesQuery = useCountryOptions(true)
  const [questionEditing, setQuestionEditing] = useState(false)
  const [eventId, setEventId] = useState(initialId)
  const savedEventId = useRef(initialId)
  const creationAttempt = useRef<{ id: string; fingerprint: string } | null>(
    null
  )
  const [values, setValues] = useState<FormValues>(() => {
    if (initialRecord) return formFromRecord(initialRecord)
    const date =
      initialStartDate ||
      localDateString(firstAllowedEventDate(blank.timezoneName, 1))
    return {
      ...blank,
      feedbackQuestions: [
        {
          id: crypto.randomUUID(),
          prompt: "How would you rate your overall experience?",
          response_type: "RATING",
          required: true,
          options: [],
          rating_max: 5,
        },
        {
          id: crypto.randomUUID(),
          prompt: "What did you find most useful?",
          response_type: "LONG_TEXT",
          required: false,
          options: [],
          rating_max: 5,
        },
        {
          id: crypto.randomUUID(),
          prompt: "What could we improve for future events?",
          response_type: "LONG_TEXT",
          required: false,
          options: [],
          rating_max: 5,
        },
      ],
      startAt: `${date}T09:00`,
      endAt: `${date}T10:00`,
      serviceHours: "1",
    }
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
  const [step, setStep] = useState(0)
  const { startAt, endAt, timezoneName, singleOvernightSession, sessions } =
    values
  const schedule = useMemo(() => {
    if (!startAt || !endAt) return null
    try {
      const windowFor = (start: string, end: string) => ({
        start_at: localDateTimeToIso(start, timezoneName),
        end_at: localDateTimeToIso(end, timezoneName),
      })
      const range = windowFor(startAt, endAt)
      if (Date.parse(range.end_at) <= Date.parse(range.start_at)) return null
      const days = singleOvernightSession
        ? []
        : sessions.map((session) => windowFor(session.startAt, session.endAt))
      if (
        days.some((day) => Date.parse(day.end_at) <= Date.parse(day.start_at))
      )
        return null
      return { ...range, sessions: days, event_id: initialId }
    } catch {
      // The date inputs validate incomplete or invalid local times.
      return null
    }
  }, [
    startAt,
    endAt,
    timezoneName,
    singleOvernightSession,
    sessions,
    initialId,
  ])
  const debounced = useDebouncedValue(schedule, 300)
  const preview = useQuery({
    queryKey: [
      ...eventKeys.all,
      "schedule-check",
      currentUser.data?.id,
      schedule,
    ],
    queryFn: ({ signal }) => checkEventSchedule(schedule!, signal),
    enabled: Boolean(
      schedule && schedule === debounced && currentUser.data?.id
    ),
    retry: false,
    placeholderData: undefined,
  })
  const checkingSchedule = Boolean(
    schedule &&
    (schedule !== debounced || preview.isPending || preview.isFetching)
  )
  const conflict =
    !checkingSchedule &&
    preview.error instanceof ApiError &&
    preview.error.code === "SCHEDULE_CONFLICT"
      ? preview.error
      : null
  const scheduleBlocked = checkingSchedule || Boolean(conflict)
  const [error, setError] = useState("")
  const [fieldErrors, setFieldErrors] = useState<
    Partial<Record<EventField, string>>
  >({})
  useEffect(() => {
    if (localBannerUrl) return () => URL.revokeObjectURL(localBannerUrl)
  }, [localBannerUrl])
  function selectBannerImage(file: File) {
    setLocalBannerUrl(URL.createObjectURL(file))
    setBannerImage({ name: file.name, size: file.size, file })
    setFieldErrors((current) => {
      const next = { ...current }
      delete next.bannerImage
      return next
    })
  }
  function clearBannerImage() {
    setLocalBannerUrl(undefined)
    setBannerImage(null)
    setFieldErrors((current) => {
      const next = { ...current }
      delete next.bannerImage
      return next
    })
  }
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
  const draftFingerprint = fingerprintDraft({
    values,
    attachments,
    bannerImage,
  })
  // Drafts save themselves; a published event is saved with the floating dock.
  const [editorKey, setEditorKey] = useState(0)
  const editorState: EditorState = {
    values,
    attachments,
    bannerImage,
    selectedOrganizations,
    selectedDzongkhags,
  }
  const [savedState, setSavedState] = useState(editorState)
  function restoreEditor(next: EditorState) {
    setValues(next.values)
    setAttachments(next.attachments)
    setBannerImage(next.bannerImage)
    setLocalBannerUrl(
      next.bannerImage?.file
        ? URL.createObjectURL(next.bannerImage.file)
        : undefined
    )
    setSelectedOrganizations(next.selectedOrganizations)
    setSelectedDzongkhags(next.selectedDzongkhags)
    setQuestionEditing(false)
    setFieldErrors({})
    setError("")
    // The rich text editor only reads its value when it mounts.
    setEditorKey((key) => key + 1)
  }
  const liveChanges = {
    dirty: liveEdit && draftFingerprint !== fingerprintDraft(savedState),
    discard() {
      restoreEditor(savedState)
      return () => restoreEditor(editorState)
    },
  }
  const lastSavedDraftFingerprint = useRef(draftFingerprint)
  const lastAutoSaveAttempt = useRef<string | null>(null)
  const resumeStepLoaded = useRef(!initialId)
  const saveInFlight = useRef<Promise<EventRecord | null> | null>(null)
  const startSaveRef = useRef<
    (options: {
      silent: boolean
      background: boolean
    }) => Promise<EventRecord | null>
  >(async () => null)
  useEffect(() => {
    if (!initialId) return
    const timeout = window.setTimeout(() => {
      try {
        const stored = window.localStorage.getItem(
          `vmis:event-draft-step-v2:${initialId}`
        )
        const previous = window.localStorage.getItem(
          `vmis:event-draft-step:${initialId}`
        )
        const storedStep =
          stored !== null
            ? Number(stored)
            : previous !== null
              ? ([0, 1, 2, 0, 3][Number(previous)] ?? 0)
              : 0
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
        `vmis:event-draft-step-v2:${eventId}`,
        String(step)
      )
    } catch {
      // Continue working if browser storage is unavailable.
    }
  }, [eventId, step])
  const bhutanId =
    countriesQuery.data?.find((country) => country.is_bhutan)?.id ?? ""
  const delegatedAudience = Boolean(
    initialRecord?.can_co_manage && !access.can("events.manage_all")
  )
  const restrictedAudience =
    !delegatedAudience &&
    (submissionPolicy.data?.restricted === true ||
      !access.can("events.manage_all"))
  const dzongkhagCoordinator =
    restrictedAudience &&
    submissionPolicy.data?.submission_mode === "APPROVAL_REQUIRED" &&
    Boolean(submissionPolicy.data.dzongkhags.length)
  const assignedOrganizations = submissionPolicy.data?.organizations ?? []
  const assignedDzongkhags = submissionPolicy.data?.dzongkhags ?? []
  const audienceEnabled =
    step === 3 &&
    !delegatedAudience &&
    !restrictedAudience &&
    !values.visibleToAll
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
    placeholderData: keepPreviousData,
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
    placeholderData: keepPreviousData,
    enabled: audienceEnabled && Boolean(bhutanId),
  })
  const canUpload = access.can(["files.upload", "files.view_own"])

  const draftMutation = useMutation({
    mutationFn: async ({
      input,
      fingerprint,
    }: {
      input: EventInput
      fingerprint: string
    }) => {
      if (savedEventId.current)
        return saveEventDraft(input, savedEventId.current)
      const firstAttempt = creationAttempt.current ?? {
        id: crypto.randomUUID(),
        fingerprint,
      }
      creationAttempt.current = firstAttempt
      const record = await saveEventDraft(input, undefined, firstAttempt.id)
      savedEventId.current = record.id
      // A prior create may have succeeded with older inputs before its response
      // was lost. Apply the latest inputs to the recovered draft.
      return firstAttempt.fingerprint === fingerprint
        ? record
        : saveEventDraft(input, record.id)
    },
    onSuccess: async (record) => {
      setEventId(record.id)
      await queryClient.cancelQueries({ queryKey: eventKeys.detail(record.id) })
      queryClient.setQueryData(eventKeys.detail(record.id), record)
      void queryClient.invalidateQueries({ queryKey: eventKeys.all })
      if (liveEdit) {
        toast.success(
          record.change_request_pending
            ? "Routine details saved. Changes affecting volunteer plans were sent for approval."
            : "Event details updated."
        )
        if (record.change_request_pending)
          router.push(`/dashboard/events/${record.id}`)
      } else if (
        !initialId &&
        !eventId &&
        window.location.pathname === "/dashboard/events/new"
      ) {
        window.history.replaceState(
          null,
          "",
          `/dashboard/events/${record.id}/edit`
        )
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
    onError: (cause) => {
      if (handleScheduleConflict(cause)) return
      const mapped = eventFormError(cause)
      if (mapped) {
        setFieldErrors(mapped.fields)
        setStep(mapped.step)
        setError("")
      } else {
        setError(
          cause instanceof Error ? cause.message : "Could not submit the event."
        )
      }
    },
  })

  function handleScheduleConflict(cause: unknown) {
    if (!(cause instanceof ApiError) || cause.code !== "SCHEDULE_CONFLICT")
      return false
    setStep(1)
    setError("")
    setFieldErrors({ schedule: cause.message })
    if (schedule) void preview.refetch()
    return true
  }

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
      if (
        key === "startAt" ||
        key === "endAt" ||
        key === "sessions" ||
        key === "timezoneName" ||
        key === "singleOvernightSession"
      )
        delete next.schedule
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
        firstScheduleDate(values.timezoneName)
      )
      if (!values.startAt || !localTimePart(values.startAt, ""))
        errors.startAt = "Select an event start date and time."
      else if (localDatePart(values.startAt) < firstAllowedDate)
        errors.startAt = "Choose today or a future date."
      if (!values.endAt || !localTimePart(values.endAt, ""))
        errors.endAt = "Select an event end date and time."
      else if (localDatePart(values.endAt) < firstAllowedDate)
        errors.endAt = "Choose today or a future date."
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
        !errors.startAt &&
        startInstant !== undefined &&
        startInstant < earliestEventStart() &&
        // An unchanged start of a live event may stay as it is.
        !(
          liveEdit &&
          initialRecord?.start_at &&
          new Date(initialRecord.start_at).getTime() === startInstant
        )
      )
        errors.startAt = `Choose a start time at least ${MINIMUM_START_LEAD_MINUTES} minutes from now.`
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
      const hybridInput =
        values.participationFormat === "HYBRID"
          ? hybridVenueFromDetails(values.meetingLink).html
          : values.venueName
      const venueText = cleanDescription(hybridInput).text
      if (values.participationFormat !== "VIRTUAL" && !venueText)
        errors.location = "Enter a venue or meeting point."
      else if (
        countWords(richTextToPlainText(hybridInput)) > EVENT_VENUE_WORD_LIMIT
      )
        errors.location = `Venue name must be ${EVENT_VENUE_WORD_LIMIT} words or fewer.`
      else if (hybridInput.length > EVENT_RICH_TEXT_MARKUP_LIMIT)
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
      if (
        values.capacity &&
        (!Number.isInteger(capacity) || capacity < 1 || capacity > 50000)
      )
        errors.capacity = "Enter a volunteer capacity from 1 to 50,000."
      if (
        !values.registrationClosesAt ||
        !localTimePart(values.registrationClosesAt, "")
      )
        errors.registrationClosesAt = "Select a registration deadline."
      else {
        // Both values are local times in the event's zone, so they compare
        // as text. An unchanged saved deadline may already have passed.
        const savedDeadline = initialRecord
          ? dateTimeInputInZone(
              initialRecord.registration_closes_at,
              initialRecord.timezone_name
            )
          : ""
        const now = dateTimeInputInZone(
          new Date().toISOString(),
          values.timezoneName
        )
        if (
          values.registrationClosesAt !== savedDeadline &&
          values.registrationClosesAt <= now
        )
          errors.registrationClosesAt =
            "Choose a registration deadline later than now."
        else if (values.startAt && values.registrationClosesAt > values.startAt)
          errors.registrationClosesAt =
            "Registration must close by the time the event starts."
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
    if (target === 3) {
      if (
        restrictedAudience &&
        (dzongkhagCoordinator
          ? !values.visibleToAll &&
            !assignedOrganizations.some(({ id }) =>
              values.organizationIds.includes(id)
            )
          : !assignedOrganizations.some(({ id }) =>
              values.organizationIds.includes(id)
            ) &&
            !assignedDzongkhags.some(({ id }) =>
              values.dzongkhagIds.includes(id)
            ) &&
            assignedDzongkhags.length !== 1 &&
            !(
              assignedDzongkhags.length === 0 &&
              assignedOrganizations.length === 1
            ))
      )
        errors.audience = "Select at least one of your assigned audiences."
      if (
        !delegatedAudience &&
        !restrictedAudience &&
        !values.visibleToAll &&
        !values.organizationIds.length &&
        !values.dzongkhagIds.length &&
        !values.audienceUsers.length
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

  async function navigateToStep(target: number) {
    if (target > step) {
      for (let previous = 0; previous < target; previous += 1) {
        if (previous === 1 && scheduleBlocked) {
          setStep(1)
          return
        }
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
    setSaving(true)
    try {
      if (saveInFlight.current) await saveInFlight.current
      return await startSaveRef.current({ silent, background: false })
    } finally {
      setSaving(false)
    }
  }

  function startSave(options: { silent: boolean; background: boolean }) {
    if (saveInFlight.current) return saveInFlight.current
    const pending = persistDraft(options).finally(() => {
      saveInFlight.current = null
    })
    saveInFlight.current = pending
    return pending
  }

  async function persistDraft({
    silent,
    background,
  }: {
    silent: boolean
    background: boolean
  }) {
    const firstStepErrors = validateStep(0)
    if (Object.keys(firstStepErrors).length > 0) {
      if (!background) {
        setStep(0)
        setFieldErrors(firstStepErrors)
        setError("")
      }
      return null
    }
    const submittedFingerprint = draftFingerprint
    lastAutoSaveAttempt.current = submittedFingerprint
    if (!background) setFieldErrors({})
    setError("")
    try {
      const fileIds: string[] = []
      for (const attachment of attachments) {
        if (attachment.id) {
          fileIds.push(attachment.id)
          continue
        }
        if (!attachment.file) continue
        let id: string
        try {
          id = await uploadEventPdf(attachment.file)
        } catch (cause) {
          throw new EventFormFieldError(
            cause instanceof Error
              ? cause.message
              : "Could not upload the PDF.",
            "attachments"
          )
        }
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
      const bannerFile = bannerImage?.file
      if (bannerFile) {
        let uploadedBannerId: string
        try {
          uploadedBannerId = await uploadEventBannerImage(bannerFile)
        } catch (cause) {
          throw new EventFormFieldError(
            cause instanceof Error
              ? cause.message
              : "Could not upload the banner image.",
            "bannerImage"
          )
        }
        bannerFileId = uploadedBannerId
        setBannerImage((current) =>
          current?.file === bannerFile
            ? { ...current, id: uploadedBannerId, file: undefined }
            : current
        )
      }
      const record = await draftMutation.mutateAsync({
        input: toInput(
          restrictedAudience && !dzongkhagCoordinator
            ? { ...values, visibleToAll: false }
            : dzongkhagCoordinator &&
                (values.visibleToAll || values.dzongkhagIds.length > 0)
              ? { ...values, visibleToAll: true }
              : values,
          fileIds,
          bannerFileId
        ),
        fingerprint: submittedFingerprint,
      })
      lastSavedDraftFingerprint.current = submittedFingerprint
      setSavedState({
        ...editorState,
        attachments: attachments
          .filter((item) => item.id || item.file)
          .map(({ name, size }, index) => ({ id: fileIds[index], name, size })),
        bannerImage:
          bannerImage && bannerFileId
            ? {
                id: bannerFileId,
                name: bannerImage.name,
                size: bannerImage.size,
              }
            : null,
      })
      return record
    } catch (cause) {
      if (handleScheduleConflict(cause)) return null
      const message =
        cause instanceof Error
          ? cause.message
          : "Could not save the event draft."
      const mapped = eventFormError(cause)
      if (mapped) {
        if (background && mapped.step !== step) {
          setError(message)
        } else {
          const currentStepErrors = Object.fromEntries(
            Object.entries(validateStep(step)).filter(([field]) =>
              Object.hasOwn(mapped.fields, field)
            )
          )
          setFieldErrors((current) => ({
            ...current,
            ...mapped.fields,
            ...currentStepErrors,
          }))
          if (!background) setStep(mapped.step)
          setError("")
        }
      } else {
        setError(message)
        if (!silent) toast.error(message)
      }
      return null
    }
  }
  useEffect(() => {
    startSaveRef.current = startSave
  })
  useEffect(() => {
    if (
      liveEdit ||
      saving ||
      !values.title.trim() ||
      !values.eventTypeId ||
      draftFingerprint === lastSavedDraftFingerprint.current ||
      draftFingerprint === lastAutoSaveAttempt.current
    )
      return
    let cancelled = false
    const timeout = window.setTimeout(async () => {
      if (saveInFlight.current) await saveInFlight.current
      if (
        !cancelled &&
        draftFingerprint !== lastSavedDraftFingerprint.current
      ) {
        void startSaveRef.current({ silent: true, background: true })
      }
    }, 900)
    return () => {
      cancelled = true
      window.clearTimeout(timeout)
    }
  }, [draftFingerprint, liveEdit, saving, values.eventTypeId, values.title])

  async function leaveEditor() {
    if (liveEdit) {
      confirmLeave(() => router.push("/dashboard/events"))
      return
    }
    const saved = await saveDraft({ silent: true })
    if (saved) router.push("/dashboard/events")
  }

  async function continueStep() {
    if (step === 1 && scheduleBlocked) return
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
    if (scheduleBlocked) return setStep(1)
    for (const invalidStep of [0, 1, 2, 3]) {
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
    if (scheduleBlocked) return setStep(1)
    for (const invalidStep of [0, 1, 2, 3]) {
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
  const stepContext = {
    values,
    delegatedAudience,
    restrictedAudience,
    dzongkhagCoordinator,
    submissionPolicy: submissionPolicy.data,
    feedbackQuestionsLocked: initialRecord?.feedback_questions_locked ?? false,
    onQuestionEditingChange: setQuestionEditing,
    fieldErrors: conflict
      ? { ...fieldErrors, schedule: conflict.message }
      : fieldErrors,
    checkingSchedule,
    scheduleUnavailable: !checkingSchedule && preview.isError && !conflict,
    update,
    options,
    attachments,
    bannerImage,
    setBannerImage,
    selectBannerImage,
    clearBannerImage,
    bannerImageUrl: bannerImage
      ? (localBannerUrl ?? bannerPreviewQuery.data)
      : undefined,
    setAttachments: (nextAttachments: SetStateAction<AttachmentDraft[]>) => {
      setAttachments(nextAttachments)
      setFieldErrors((current) => {
        const next = { ...current }
        delete next.attachments
        return next
      })
    },
    canUpload,
    localDatePart,
    localTimePart,
    localDateString,
    firstAllowedEventDate: firstScheduleDate,
    search,
    setSearch,
    audienceSearch,
    setAudienceSearch,
    organizationPage,
    setOrganizationPage,
    selectedOrganizations,
    setSelectedOrganizations,
    selectedDzongkhags,
    setSelectedDzongkhags,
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
        disabled={questionEditing || saving || publishMutation.isPending}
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
      <StepProgress
        label="Event form progress"
        className="mb-5"
        steps={steps.map((item) => ({ label: item.title }))}
        current={step}
        disabled={questionEditing || saving || publishMutation.isPending}
        onSelect={(index) => void navigateToStep(index)}
      />
      <section key={editorKey}>
        {step === 0 && (
          <div className="space-y-6">
            <EventFormBasicsStep context={stepContext} />
            <section className="space-y-4 border-t pt-6">
              <h2 className="font-semibold">
                Impact alignment{" "}
                <span className="font-normal text-muted-foreground">
                  (optional)
                </span>
              </h2>
              <EventFormImpactStep context={stepContext} />
            </section>
          </div>
        )}

        {step === 1 && <EventFormScheduleStep context={stepContext} />}

        {step === 2 && <EventFormRequirementsStep context={stepContext} />}

        {step === 3 && <EventFormAudienceStep context={stepContext} />}

        {liveEdit && Boolean(initialRecord?.registered_count) && (
          <p className="mt-4 text-sm text-muted-foreground">
            Volunteers are registered. Keep the schedule, venue, meeting
            details, audience, eligibility, allowance, and credited hours as
            saved. Capacity must cover all registered volunteers.
          </p>
        )}
        {(error || (step === 3 && submissionPolicy.isError)) && (
          <FieldError className="mt-4">
            {error || submissionPolicy.error?.message}
          </FieldError>
        )}
        <div className="mt-6 flex flex-wrap items-center justify-between gap-3 border-t pt-5">
          {!liveEdit && (
            <Button
              type="button"
              variant="outline"
              disabled={questionEditing || saving || publishMutation.isPending}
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
                questionEditing ||
                saving ||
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
                disabled={
                  saving || options.isPending || (step === 1 && scheduleBlocked)
                }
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
                  questionEditing ||
                  (!liveEdit && !access.can("events.publish")) ||
                  saving ||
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
      {liveEdit && (
        <FormActions
          changes={liveChanges}
          pending={saving}
          disabled={questionEditing}
          submitLabel="Save changes"
          onSave={() => void savePublishedChanges()}
        />
      )}
    </main>
  )
}
