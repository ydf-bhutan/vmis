"use client"

import { useMemo, useState } from "react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import {
  ArrowLeft,
  ArrowRight,
  CalendarDays,
  Check,
  FileText,
  Info,
  Save,
  Upload,
  X,
} from "lucide-react"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Calendar } from "@/components/ui/calendar"
import { Checkbox } from "@/components/ui/checkbox"
import { FieldError } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Switch } from "@/components/ui/switch"
import { Textarea } from "@/components/ui/textarea"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useCountryOptions } from "@/features/locations/hooks/use-public-locations"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import {
  eventKeys,
  getAudienceDzongkhags,
  getAudienceOrganizations,
  getEvent,
  saveEventDraft,
  submitEvent,
  type EventInput,
  type EventAudienceTarget,
  type EventRecord,
} from "@/features/events/api/events-api"
import {
  uploadEventPdf,
  validateEventPdf,
} from "@/features/events/api/event-upload"
import {
  useEventOptions,
  useEventSubmissionPolicy,
} from "@/features/events/hooks/use-events"

const steps = [
  {
    title: "Event details",
    description: "Provide a name, description, and supporting information.",
  },
  {
    title: "Schedule & location",
    description:
      "Set the start and end times and specify where it will take place.",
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
type FormValues = {
  title: string
  eventTypeId: string
  description: string
  startAt: string
  endAt: string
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
  organizationIds: string[]
  dzongkhagIds: string[]
}
type AttachmentDraft = { id?: string; name: string; size: number; file?: File }
type EventField =
  | "title"
  | "eventTypeId"
  | "startAt"
  | "endAt"
  | "location"
  | "capacity"
  | "registrationClosesAt"
  | "minAge"
  | "maxAge"
  | "allowanceAmount"
  | "allowancePaymentBasis"
  | "audience"
const blank: FormValues = {
  title: "",
  eventTypeId: "",
  description: "",
  startAt: "",
  endAt: "",
  registrationClosesAt: "",
  participationFormat: "IN_PERSON",
  venueName: "",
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
  organizationIds: [],
  dzongkhagIds: [],
}

function toLocalDateTime(value: string | null) {
  if (!value) return ""
  const date = new Date(value)
  return new Date(date.getTime() - date.getTimezoneOffset() * 60_000)
    .toISOString()
    .slice(0, 16)
}
function toIsoDateTime(value: string) {
  return value ? new Date(value).toISOString() : null
}
function localDatePart(value: string) {
  return value.slice(0, 10)
}
function localTimePart(value: string, fallback: string) {
  return value.slice(11, 16) || fallback
}
function localDateString(date: Date) {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, "0")
  const day = String(date.getDate()).padStart(2, "0")
  return `${year}-${month}-${day}`
}
function firstAllowedEventDate() {
  const date = new Date()
  date.setHours(0, 0, 0, 0)
  date.setDate(date.getDate() + 1)
  return date
}
function formFromRecord(record: EventRecord): FormValues {
  return {
    title: record.title,
    eventTypeId: record.event_type_id,
    description: record.description ?? "",
    startAt: toLocalDateTime(record.start_at),
    endAt: toLocalDateTime(record.end_at),
    registrationClosesAt: toLocalDateTime(record.registration_closes_at),
    participationFormat: record.participation_format,
    venueName: record.venue_name ?? "",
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
  }
}
function toInput(values: FormValues, attachmentIds: string[]): EventInput {
  return {
    title: values.title.trim(),
    event_type_id: values.eventTypeId,
    description: values.description.trim() || null,
    start_at: toIsoDateTime(values.startAt),
    end_at: toIsoDateTime(values.endAt),
    registration_closes_at: toIsoDateTime(values.registrationClosesAt),
    participation_format: values.participationFormat,
    venue_name: values.venueName.trim() || null,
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
  }
}

export function EventFormPage({ eventId }: { eventId?: string }) {
  return (
    <PermissionGate permissions={eventId ? "events.update" : "events.create"}>
      <EventFormContent eventId={eventId} />
    </PermissionGate>
  )
}

function EventFormContent({ eventId: initialId }: { eventId?: string }) {
  const eventQuery = useQuery({
    queryKey: eventKeys.detail(initialId ?? ""),
    queryFn: ({ signal }) => getEvent(initialId!, signal),
    enabled: Boolean(initialId),
  })

  if (initialId && eventQuery.isPending)
    return (
      <main className="mx-auto max-w-[1050px] p-5 text-sm text-muted-foreground">
        Loading event draft…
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
    !new Set(["DRAFT", "REJECTED"]).has(eventQuery.data.status)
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

  return (
    <EventFormEditor
      key={initialId ?? "new"}
      initialId={initialId}
      initialRecord={eventQuery.data}
    />
  )
}

function EventFormEditor({
  initialId,
  initialRecord,
}: {
  initialId?: string
  initialRecord?: EventRecord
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
  const countriesQuery = useCountryOptions(true)
  const [eventId, setEventId] = useState(initialId)
  const [values, setValues] = useState(() =>
    initialRecord ? formFromRecord(initialRecord) : blank
  )
  const [attachments, setAttachments] = useState<AttachmentDraft[]>(
    () =>
      initialRecord?.attachments.map((file) => ({
        id: file.id,
        name: file.original_filename,
        size: file.size_bytes ?? 0,
      })) ?? []
  )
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
      if (!initialId) router.replace(`/dashboard/events/${record.id}/edit`)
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
        delete next.minAge
        delete next.maxAge
      }
      return next
    })
  }
  function toggleId(
    key: "skillIds" | "focusAreaIds" | "sdgIds" | "gnhPillarIds",
    id: string,
    checked: boolean
  ) {
    update(
      key,
      checked ? [...values[key], id] : values[key].filter((item) => item !== id)
    )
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
      return errors
    }
    if (target === 1) {
      const firstAllowedDate = localDateString(firstAllowedEventDate())
      if (!values.startAt || !localTimePart(values.startAt, ""))
        errors.startAt = "Select an event start date and time."
      else if (localDatePart(values.startAt) < firstAllowedDate)
        errors.startAt = "Choose a start date at least one day from today."
      if (!values.endAt || !localTimePart(values.endAt, ""))
        errors.endAt = "Select an event end date and time."
      else if (localDatePart(values.endAt) < firstAllowedDate)
        errors.endAt = "End date cannot be in the past or today."
      else if (
        values.startAt &&
        localDatePart(values.endAt) < localDatePart(values.startAt)
      )
        errors.endAt = "End date must be on or after the start date."
      else if (
        values.startAt &&
        new Date(values.endAt) <= new Date(values.startAt)
      )
        errors.endAt = "End time must be after start time."
      if (values.participationFormat !== "VIRTUAL" && !values.venueName.trim())
        errors.location = "Enter a venue or meeting point."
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
      else if (
        values.startAt &&
        new Date(values.registrationClosesAt) > new Date(values.startAt)
      )
        errors.registrationClosesAt =
          "Registration deadline must be on or before the event start."
      if (
        values.ageEnabled &&
        values.minAge &&
        values.maxAge &&
        Number(values.minAge) > Number(values.maxAge)
      )
        errors.maxAge = "Maximum age must be at least the minimum age."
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
    if (
      target === 4 &&
      !values.visibleToAll &&
      !values.organizationIds.length &&
      !values.dzongkhagIds.length
    )
      errors.audience = "Select at least one organization or Dzongkhag."
    return errors
  }

  async function saveDraft() {
    if (saving) return null
    const firstStepErrors = validateStep(0)
    if (Object.keys(firstStepErrors).length > 0) {
      setStep(0)
      setFieldErrors(firstStepErrors)
      setError("")
      return null
    }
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
      return await draftMutation.mutateAsync({
        input: toInput(values, fileIds),
        id: eventId,
      })
    } catch (cause) {
      const message =
        cause instanceof Error
          ? cause.message
          : "Could not save the event draft."
      setError(message)
      toast.error(message)
      return null
    } finally {
      setSaving(false)
    }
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
  const selectedOption = (field: "focus" | "sdg" | "gnh", name: string) => {
    const term = search[field].trim().toLowerCase()
    return !term || name.toLowerCase().includes(term)
  }

  return (
    <main className="mx-auto w-full max-w-[1050px] p-5 sm:p-7 lg:p-10">
      <Button
        variant="outline"
        nativeButton={false}
        render={<Link href="/dashboard/events" />}
        className="mb-5 h-8 gap-2 bg-card"
      >
        <ArrowLeft className="size-4" /> Back
      </Button>
      <div className="mb-6">
        <h1 className="flex items-center gap-2 text-xl font-semibold">
          <CalendarDays className="size-5" />
          {eventId ? "Edit event" : "Create event"}
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Enter the event details below. Save your progress as a draft and
          return later.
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
      <div className="mb-4 grid grid-cols-2 gap-2 rounded-xl border bg-muted/30 p-3 sm:grid-cols-5">
        {steps.map((item, index) => (
          <div
            key={item.title}
            className={`flex items-center gap-2 rounded-lg px-2 py-2 text-xs sm:flex-col sm:gap-1 sm:text-center ${index === step ? "bg-card font-medium text-primary shadow-sm" : index < step ? "text-foreground" : "text-muted-foreground"}`}
          >
            <span
              className={`grid size-6 shrink-0 place-items-center rounded-full border ${index <= step ? "border-primary text-primary" : "border-muted-foreground/40"}`}
            >
              {index < step ? <Check className="size-3.5" /> : index + 1}
            </span>
            <span>{item.title}</span>
          </div>
        ))}
      </div>
      <section className="rounded-xl border border-border bg-card p-5 sm:p-6">
        <div className="mb-5 rounded-lg border bg-muted/20 px-3 py-2.5">
          <p className="text-sm font-medium">{steps[step].title}</p>
          <p className="text-xs text-muted-foreground">
            {steps[step].description}
          </p>
        </div>

        {step === 0 && (
          <div className="space-y-5">
            <div className="space-y-2">
              <Label htmlFor="event-title">Event name *</Label>
              <Input
                id="event-title"
                aria-invalid={Boolean(fieldErrors.title)}
                aria-describedby={
                  fieldErrors.title ? "event-title-error" : undefined
                }
                maxLength={255}
                value={values.title}
                onChange={(event) => update("title", event.target.value)}
                placeholder="e.g. Community service"
                className="h-10 bg-card"
              />
              {fieldErrors.title && (
                <FieldError id="event-title-error">
                  {fieldErrors.title}
                </FieldError>
              )}
            </div>
            <div className="space-y-2">
              <Label htmlFor="event-type">Event type *</Label>
              <Select
                value={values.eventTypeId || null}
                onValueChange={(value) => update("eventTypeId", value ?? "")}
                items={(options.data?.eventTypes ?? []).map((item) => ({
                  value: item.id,
                  label: item.name,
                }))}
              >
                <SelectTrigger
                  id="event-type"
                  aria-invalid={Boolean(fieldErrors.eventTypeId)}
                  aria-describedby={
                    fieldErrors.eventTypeId ? "event-type-error" : undefined
                  }
                  className="w-full bg-card"
                >
                  <SelectValue
                    placeholder={
                      options.isPending
                        ? "Loading event types…"
                        : "Select an event type"
                    }
                  />
                </SelectTrigger>
                <SelectContent searchable>
                  {(options.data?.eventTypes ?? []).map((item) => (
                    <SelectItem key={item.id} value={item.id}>
                      {item.name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
              {fieldErrors.eventTypeId && (
                <FieldError id="event-type-error">
                  {fieldErrors.eventTypeId}
                </FieldError>
              )}
              {options.isError && (
                <p role="alert" className="text-xs text-destructive">
                  Could not load event types.{" "}
                  <Button
                    type="button"
                    size="sm"
                    variant="link"
                    onClick={() => void options.refetch()}
                    className="h-auto p-0"
                  >
                    Retry
                  </Button>
                </p>
              )}
            </div>
            <div className="space-y-2">
              <Label htmlFor="event-description">Event description</Label>
              <Textarea
                id="event-description"
                value={values.description}
                onChange={(event) => update("description", event.target.value)}
                maxLength={10000}
                rows={5}
                placeholder="Describe the event purpose, planned activities, and what volunteers should expect."
                className="min-h-32 resize-y bg-card"
              />
              <p className="text-right text-xs text-muted-foreground">
                {values.description.length}/10,000 characters
              </p>
            </div>
            <div className="space-y-2">
              <Label>Attachments (optional)</Label>
              <div className="rounded-xl border border-dashed bg-muted/10 p-5 text-center sm:p-7">
                <Upload className="mx-auto mb-3 size-6 text-muted-foreground" />
                <p className="text-sm">
                  <span className="font-medium text-primary">
                    Upload PDF files
                  </span>{" "}
                  or choose files below
                </p>
                <p className="mt-1 text-xs text-muted-foreground">
                  PDF, up to 10 MB each, 10 files maximum
                </p>
                <Input
                  id="event-attachments"
                  type="file"
                  accept="application/pdf,.pdf"
                  multiple
                  className="mx-auto mt-4 max-w-sm bg-card"
                  disabled={!canUpload}
                  onChange={(event) => {
                    addFiles(event.target.files)
                    event.currentTarget.value = ""
                  }}
                />
                {!canUpload && (
                  <p className="mt-2 text-xs text-muted-foreground">
                    File upload and view-own permissions are required.
                  </p>
                )}
              </div>
              {attachments.length > 0 && (
                <div className="space-y-2">
                  {attachments.map((file, index) => (
                    <div
                      key={`${file.name}-${file.id ?? index}`}
                      className="flex items-center gap-2 rounded-lg border px-3 py-2 text-sm"
                    >
                      <FileText className="size-4 shrink-0 text-muted-foreground" />
                      <span className="min-w-0 flex-1 truncate">
                        {file.name}
                      </span>
                      <span className="text-xs text-muted-foreground">
                        {(file.size / 1024 / 1024).toFixed(1)} MB
                      </span>
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon-sm"
                        aria-label={`Remove ${file.name}`}
                        onClick={() =>
                          setAttachments((current) =>
                            current.filter(
                              (_, itemIndex) => itemIndex !== index
                            )
                          )
                        }
                      >
                        <X className="size-4" />
                      </Button>
                    </div>
                  ))}
                  <p className="text-right text-xs text-muted-foreground">
                    Total size {(attachmentSize / 1024 / 1024).toFixed(1)} MB
                  </p>
                </div>
              )}
            </div>
          </div>
        )}

        {step === 1 && (
          <div className="grid gap-5 sm:grid-cols-2">
            <div className="space-y-2">
              <Label htmlFor="event-start">
                Start date & time <span aria-hidden="true">*</span>
              </Label>
              <Calendar
                id="event-start"
                value={localDatePart(values.startAt)}
                timeValue={localTimePart(values.startAt, "")}
                timeLabel="Start time"
                onValueChange={(date) =>
                  update(
                    "startAt",
                    date
                      ? `${date}T${localTimePart(values.startAt, "09:00")}`
                      : ""
                  )
                }
                onTimeChange={(time) =>
                  update(
                    "startAt",
                    values.startAt
                      ? `${localDatePart(values.startAt)}T${time}`
                      : ""
                  )
                }
                disabled={(date) => date < firstAllowedEventDate()}
                aria-invalid={Boolean(fieldErrors.startAt)}
                aria-describedby={
                  fieldErrors.startAt ? "event-start-error" : undefined
                }
              />
              {fieldErrors.startAt && (
                <FieldError id="event-start-error">
                  {fieldErrors.startAt}
                </FieldError>
              )}
            </div>
            <div className="space-y-2">
              <Label htmlFor="event-end">
                End date & time <span aria-hidden="true">*</span>
              </Label>
              <Calendar
                id="event-end"
                value={localDatePart(values.endAt)}
                timeValue={localTimePart(values.endAt, "")}
                timeLabel="End time"
                onValueChange={(date) =>
                  update(
                    "endAt",
                    date
                      ? `${date}T${localTimePart(values.endAt, "10:00")}`
                      : ""
                  )
                }
                onTimeChange={(time) =>
                  update(
                    "endAt",
                    values.endAt ? `${localDatePart(values.endAt)}T${time}` : ""
                  )
                }
                disabled={(date) => {
                  const startDate = values.startAt
                    ? new Date(`${localDatePart(values.startAt)}T00:00:00`)
                    : firstAllowedEventDate()
                  const minimumDate = new Date(firstAllowedEventDate())
                  if (startDate > minimumDate)
                    minimumDate.setTime(startDate.getTime())
                  return date < minimumDate
                }}
                aria-invalid={Boolean(fieldErrors.endAt)}
                aria-describedby={
                  fieldErrors.endAt ? "event-end-error" : undefined
                }
              />
              {fieldErrors.endAt && (
                <FieldError id="event-end-error">
                  {fieldErrors.endAt}
                </FieldError>
              )}
            </div>
            <div className="space-y-2 sm:col-span-2">
              <Label htmlFor="event-format">Participation format</Label>
              <Select
                value={values.participationFormat}
                onValueChange={(value) =>
                  update(
                    "participationFormat",
                    (value ?? "IN_PERSON") as FormValues["participationFormat"]
                  )
                }
                items={[
                  { value: "IN_PERSON", label: "In person" },
                  { value: "VIRTUAL", label: "Virtual" },
                  { value: "HYBRID", label: "Hybrid" },
                ]}
              >
                <SelectTrigger id="event-format" className="w-full bg-card">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="IN_PERSON">In person</SelectItem>
                  <SelectItem value="VIRTUAL">Virtual</SelectItem>
                  <SelectItem value="HYBRID">Hybrid</SelectItem>
                </SelectContent>
              </Select>
            </div>
            {values.participationFormat !== "VIRTUAL" && (
              <>
                <div className="space-y-2 sm:col-span-2">
                  <Label htmlFor="venue">Venue name or meeting point *</Label>
                  <Input
                    id="venue"
                    aria-invalid={Boolean(fieldErrors.location)}
                    aria-describedby={
                      fieldErrors.location ? "event-location-error" : undefined
                    }
                    maxLength={255}
                    value={values.venueName}
                    onChange={(event) =>
                      update("venueName", event.target.value)
                    }
                    placeholder="Enter a venue name or meeting point"
                    className="bg-card"
                  />
                </div>
                {fieldErrors.location && (
                  <div className="sm:col-span-2">
                    <FieldError id="event-location-error">
                      {fieldErrors.location}
                    </FieldError>
                  </div>
                )}
              </>
            )}
          </div>
        )}

        {step === 2 && (
          <div className="space-y-5">
            <div className="grid gap-5 sm:grid-cols-2">
              <div className="space-y-2">
                <Label htmlFor="event-capacity">
                  Number of volunteers needed *
                </Label>
                <Input
                  id="event-capacity"
                  aria-invalid={Boolean(fieldErrors.capacity)}
                  aria-describedby={
                    fieldErrors.capacity ? "event-capacity-error" : undefined
                  }
                  type="number"
                  min={1}
                  max={50000}
                  value={values.capacity}
                  onChange={(event) => update("capacity", event.target.value)}
                  placeholder="Enter volunteer capacity"
                  className="bg-card"
                />
                {fieldErrors.capacity && (
                  <FieldError id="event-capacity-error">
                    {fieldErrors.capacity}
                  </FieldError>
                )}
              </div>
              <div className="space-y-2">
                <Label htmlFor="registration-deadline">
                  Registration deadline <span aria-hidden="true">*</span>
                </Label>
                <Calendar
                  id="registration-deadline"
                  value={localDatePart(values.registrationClosesAt)}
                  timeValue={localTimePart(values.registrationClosesAt, "")}
                  timeLabel="Registration deadline time"
                  onValueChange={(date) =>
                    update(
                      "registrationClosesAt",
                      date
                        ? `${date}T${localTimePart(
                            values.registrationClosesAt,
                            values.startAt &&
                              localDatePart(values.startAt) === date
                              ? localTimePart(values.startAt, "17:00")
                              : "17:00"
                          )}`
                        : ""
                    )
                  }
                  onTimeChange={(time) =>
                    update(
                      "registrationClosesAt",
                      values.registrationClosesAt
                        ? `${localDatePart(values.registrationClosesAt)}T${time}`
                        : ""
                    )
                  }
                  disabled={(date) =>
                    Boolean(
                      values.startAt &&
                      localDatePart(values.startAt) < localDateString(date)
                    )
                  }
                  aria-invalid={Boolean(fieldErrors.registrationClosesAt)}
                  aria-describedby={
                    fieldErrors.registrationClosesAt
                      ? "registration-deadline-error"
                      : undefined
                  }
                />
                {fieldErrors.registrationClosesAt && (
                  <FieldError id="registration-deadline-error">
                    {fieldErrors.registrationClosesAt}
                  </FieldError>
                )}
              </div>
            </div>
            <div className="flex items-center justify-between rounded-lg border px-4 py-3">
              <div>
                <Label htmlFor="age-eligibility">Age eligibility</Label>
                <p className="text-xs text-muted-foreground">
                  Set optional age limits for participants.
                </p>
              </div>
              <Switch
                id="age-eligibility"
                checked={values.ageEnabled}
                onCheckedChange={(checked) => update("ageEnabled", checked)}
              />
            </div>
            {values.ageEnabled && (
              <div className="grid gap-5 sm:grid-cols-2">
                <div className="space-y-2">
                  <Label htmlFor="min-age">Minimum age</Label>
                  <Input
                    id="min-age"
                    aria-invalid={Boolean(fieldErrors.minAge)}
                    aria-describedby={
                      fieldErrors.minAge ? "min-age-error" : undefined
                    }
                    type="number"
                    min={0}
                    max={120}
                    value={values.minAge}
                    onChange={(event) => update("minAge", event.target.value)}
                    className="bg-card"
                  />
                  {fieldErrors.minAge && (
                    <FieldError id="min-age-error">
                      {fieldErrors.minAge}
                    </FieldError>
                  )}
                </div>
                <div className="space-y-2">
                  <Label htmlFor="max-age">Maximum age</Label>
                  <Input
                    id="max-age"
                    aria-invalid={Boolean(fieldErrors.maxAge)}
                    aria-describedby={
                      fieldErrors.maxAge ? "max-age-error" : undefined
                    }
                    type="number"
                    min={0}
                    max={120}
                    value={values.maxAge}
                    onChange={(event) => update("maxAge", event.target.value)}
                    className="bg-card"
                  />
                  {fieldErrors.maxAge && (
                    <FieldError id="max-age-error">
                      {fieldErrors.maxAge}
                    </FieldError>
                  )}
                </div>
              </div>
            )}
            <div className="space-y-2">
              <Label htmlFor="gender-eligibility">Gender eligibility</Label>
              <Select
                value={values.gender}
                onValueChange={(value) =>
                  update("gender", (value ?? "ALL") as FormValues["gender"])
                }
                items={[
                  { value: "ALL", label: "All genders" },
                  { value: "FEMALE", label: "Female" },
                  { value: "MALE", label: "Male" },
                  { value: "OTHER", label: "Other" },
                ]}
              >
                <SelectTrigger
                  id="gender-eligibility"
                  className="w-full bg-card"
                >
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="ALL">All genders</SelectItem>
                  <SelectItem value="FEMALE">Female</SelectItem>
                  <SelectItem value="MALE">Male</SelectItem>
                  <SelectItem value="OTHER">Other</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-4 rounded-lg border px-4 py-3">
              <div className="flex items-center justify-between">
                <div>
                  <Label htmlFor="allowance">Volunteer allowance</Label>
                  <p className="text-xs text-muted-foreground">
                    Enable if volunteers will receive an allowance.
                  </p>
                </div>
                <Switch
                  id="allowance"
                  checked={values.allowance}
                  onCheckedChange={(checked) => {
                    update("allowance", checked)
                    if (!checked) {
                      update("allowanceAmount", "")
                      update("allowancePaymentBasis", null)
                    }
                  }}
                />
              </div>
              {values.allowance && (
                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-2">
                    <Label htmlFor="allowance-amount">
                      Allowance amount (Nu.) <span aria-hidden="true">*</span>
                    </Label>
                    <Input
                      id="allowance-amount"
                      type="number"
                      min={0.01}
                      max={99999999.99}
                      step={0.01}
                      value={values.allowanceAmount}
                      onChange={(event) =>
                        update("allowanceAmount", event.target.value)
                      }
                      placeholder="Enter the amount each volunteer will receive."
                      aria-invalid={Boolean(fieldErrors.allowanceAmount)}
                      aria-describedby={
                        fieldErrors.allowanceAmount
                          ? "allowance-amount-error"
                          : undefined
                      }
                      className="bg-card"
                    />
                    {fieldErrors.allowanceAmount && (
                      <FieldError id="allowance-amount-error">
                        {fieldErrors.allowanceAmount}
                      </FieldError>
                    )}
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="allowance-payment-basis">
                      Payment basis <span aria-hidden="true">*</span>
                    </Label>
                    <Select
                      value={values.allowancePaymentBasis}
                      onValueChange={(value) =>
                        update(
                          "allowancePaymentBasis",
                          (value ??
                            null) as EventInput["allowance_payment_basis"]
                        )
                      }
                      items={[
                        { value: "FIXED_AMOUNT", label: "Fixed amount" },
                        { value: "PER_DAY", label: "Per day" },
                        { value: "PER_HOUR", label: "Per hour" },
                      ]}
                    >
                      <SelectTrigger
                        id="allowance-payment-basis"
                        aria-invalid={Boolean(
                          fieldErrors.allowancePaymentBasis
                        )}
                        aria-describedby={
                          fieldErrors.allowancePaymentBasis
                            ? "allowance-payment-basis-error"
                            : undefined
                        }
                        className="w-full bg-card"
                      >
                        <SelectValue placeholder="Select fixed amount, per day, or per hour" />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="FIXED_AMOUNT">
                          Fixed amount
                        </SelectItem>
                        <SelectItem value="PER_DAY">Per day</SelectItem>
                        <SelectItem value="PER_HOUR">Per hour</SelectItem>
                      </SelectContent>
                    </Select>
                    {fieldErrors.allowancePaymentBasis && (
                      <FieldError id="allowance-payment-basis-error">
                        {fieldErrors.allowancePaymentBasis}
                      </FieldError>
                    )}
                  </div>
                </div>
              )}
            </div>
            <div className="space-y-2">
              <Label>Required skills</Label>
              <p className="text-xs text-muted-foreground">
                Select any skills volunteers should have. Leave blank if none
                are required.
              </p>
              {options.data?.skills.length ? (
                <div className="grid gap-2 sm:grid-cols-2">
                  {options.data.skills.map((item) => (
                    <label
                      key={item.id}
                      className="flex items-center gap-2 rounded-md border px-3 py-2 text-sm"
                    >
                      <Checkbox
                        checked={values.skillIds.includes(item.id)}
                        onCheckedChange={(checked) =>
                          toggleId("skillIds", item.id, checked === true)
                        }
                      />
                      {item.name}
                    </label>
                  ))}
                </div>
              ) : (
                <p className="rounded-lg border p-3 text-sm text-muted-foreground">
                  {options.isPending
                    ? "Loading skills…"
                    : "No active skills are available."}
                </p>
              )}
            </div>
          </div>
        )}

        {step === 3 && (
          <div className="space-y-4">
            {(
              [
                {
                  title: "Focus areas",
                  description:
                    "Choose the programme areas this event directly supports.",
                  key: "focusAreaIds",
                  searchKey: "focus",
                  rows: options.data?.focusAreas ?? [],
                  placeholder: "Search focus areas",
                },
                {
                  title: "Sustainable Development Goals",
                  description:
                    "Select only the SDGs meaningfully connected to this event.",
                  key: "sdgIds",
                  searchKey: "sdg",
                  rows: options.data?.sdgs ?? [],
                  placeholder: "Search SDGs",
                },
                {
                  title: "GNH pillars",
                  description:
                    "Identify the Gross National Happiness pillars supported.",
                  key: "gnhPillarIds",
                  searchKey: "gnh",
                  rows: options.data?.gnhPillars ?? [],
                  placeholder: "Search GNH pillars",
                },
              ] as const
            ).map((group) => (
              <div
                key={group.title}
                className="rounded-xl border bg-muted/10 p-4"
              >
                <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                  <div>
                    <p className="text-sm font-medium">{group.title}</p>
                    <p className="text-xs text-muted-foreground">
                      {group.description}
                    </p>
                  </div>
                  <Input
                    aria-label={group.placeholder}
                    placeholder={group.placeholder}
                    value={search[group.searchKey]}
                    onChange={(event) =>
                      setSearch((current) => ({
                        ...current,
                        [group.searchKey]: event.target.value,
                      }))
                    }
                    className="h-9 bg-card sm:max-w-xs"
                  />
                </div>
                {options.isPending ? (
                  <p className="mt-3 text-sm text-muted-foreground">
                    Loading options…
                  </p>
                ) : options.isError ? (
                  <div role="alert" className="mt-3 text-sm text-destructive">
                    Could not load catalog options.{" "}
                    <Button
                      type="button"
                      size="sm"
                      variant="link"
                      onClick={() => void options.refetch()}
                      className="h-auto p-0"
                    >
                      Retry
                    </Button>
                  </div>
                ) : (
                  <div className="mt-3 grid gap-2 sm:grid-cols-2">
                    {group.rows
                      .filter((item) =>
                        selectedOption(group.searchKey, item.name)
                      )
                      .map((item) => {
                        const key = group.key
                        const checked = values[key].includes(item.id)
                        return (
                          <label
                            key={item.id}
                            className="flex items-center gap-2 rounded-md px-1 py-1 text-sm"
                          >
                            <Checkbox
                              checked={checked}
                              onCheckedChange={(value) =>
                                toggleId(key, item.id, value === true)
                              }
                            />
                            {item.name}
                          </label>
                        )
                      })}
                    {group.rows.filter((item) =>
                      selectedOption(group.searchKey, item.name)
                    ).length === 0 && (
                      <p className="py-2 text-sm text-muted-foreground">
                        No matching records.
                      </p>
                    )}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}

        {step === 4 && (
          <div className="space-y-3">
            <div className="flex items-center justify-between rounded-lg border px-4 py-4">
              <div>
                <Label htmlFor="visible-volunteers">All volunteers</Label>
                <p className="text-sm text-muted-foreground">
                  Make this event visible to all registered volunteers when it
                  is published.
                </p>
              </div>
              <Switch
                id="visible-volunteers"
                checked={values.visibleToAll}
                onCheckedChange={(checked) => update("visibleToAll", checked)}
              />
            </div>
            {!values.visibleToAll && (
              <>
                <div className="rounded-xl border bg-muted/10 p-4">
                  <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                    <div>
                      <p className="text-sm font-medium">Select Organization</p>
                      <p className="text-xs text-muted-foreground">
                        Choose organizations whose volunteers can view this
                        event.
                      </p>
                    </div>
                    <Input
                      aria-label="Search organizations"
                      placeholder="Search organization"
                      value={audienceSearch.organization}
                      onChange={(event) => {
                        setAudienceSearch((current) => ({
                          ...current,
                          organization: event.target.value,
                        }))
                        setOrganizationPage(1)
                      }}
                      className="h-9 bg-card sm:max-w-xs"
                    />
                  </div>
                  {organizationsQuery.isPending ? (
                    <p className="mt-3 text-sm text-muted-foreground">
                      Loading active organizations…
                    </p>
                  ) : organizationsQuery.isError ? (
                    <div role="alert" className="mt-3 text-sm text-destructive">
                      Could not load organizations.{" "}
                      <Button
                        type="button"
                        size="sm"
                        variant="link"
                        onClick={() => void organizationsQuery.refetch()}
                        className="h-auto p-0"
                      >
                        Retry
                      </Button>
                    </div>
                  ) : (
                    <>
                      <div className="mt-3 grid gap-2 sm:grid-cols-2">
                        {organizationsQuery.data.data.map((organization) => (
                          <label
                            key={organization.id}
                            className="flex items-center gap-2 rounded-md px-1 py-1 text-sm"
                          >
                            <Checkbox
                              checked={values.organizationIds.includes(
                                organization.id
                              )}
                              onCheckedChange={(checked) =>
                                toggleAudienceTarget(
                                  "organizationIds",
                                  organization,
                                  checked === true
                                )
                              }
                            />
                            {organization.name}
                          </label>
                        ))}
                        {organizationsQuery.data.data.length === 0 && (
                          <p className="py-2 text-sm text-muted-foreground">
                            No active organizations match your search.
                          </p>
                        )}
                      </div>
                      {organizationsQuery.data.meta.total_pages > 1 && (
                        <div className="mt-3 flex items-center justify-between border-t pt-3 text-xs text-muted-foreground">
                          <span>
                            Page {organizationsQuery.data.meta.page} of{" "}
                            {organizationsQuery.data.meta.total_pages}
                          </span>
                          <div className="flex gap-2">
                            <Button
                              type="button"
                              size="sm"
                              variant="outline"
                              disabled={
                                !organizationsQuery.data.meta.has_previous
                              }
                              onClick={() =>
                                setOrganizationPage((page) =>
                                  Math.max(1, page - 1)
                                )
                              }
                            >
                              Previous
                            </Button>
                            <Button
                              type="button"
                              size="sm"
                              variant="outline"
                              disabled={!organizationsQuery.data.meta.has_next}
                              onClick={() =>
                                setOrganizationPage((page) => page + 1)
                              }
                            >
                              Next
                            </Button>
                          </div>
                        </div>
                      )}
                    </>
                  )}
                  {selectedOrganizations.length > 0 && (
                    <div className="mt-3 flex flex-wrap gap-2 border-t pt-3">
                      {selectedOrganizations.map((organization) => (
                        <Button
                          key={organization.id}
                          type="button"
                          variant="outline"
                          size="sm"
                          onClick={() =>
                            toggleAudienceTarget(
                              "organizationIds",
                              organization,
                              false
                            )
                          }
                          className="gap-1"
                        >
                          {organization.name}
                          <X className="size-3.5" />
                        </Button>
                      ))}
                    </div>
                  )}
                </div>
                <div className="rounded-xl border bg-muted/10 p-4">
                  <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                    <div>
                      <p className="text-sm font-medium">Select Dzongkhag</p>
                      <p className="text-xs text-muted-foreground">
                        Choose Dzongkhags where volunteers can view this event.
                      </p>
                    </div>
                    <Input
                      aria-label="Search Dzongkhags"
                      placeholder="Search Dzongkhag"
                      value={audienceSearch.dzongkhag}
                      onChange={(event) =>
                        setAudienceSearch((current) => ({
                          ...current,
                          dzongkhag: event.target.value,
                        }))
                      }
                      className="h-9 bg-card sm:max-w-xs"
                    />
                  </div>
                  {countriesQuery.isError ? (
                    <div role="alert" className="mt-3 text-sm text-destructive">
                      Could not load countries.{" "}
                      <Button
                        type="button"
                        size="sm"
                        variant="link"
                        onClick={() => void countriesQuery.refetch()}
                        className="h-auto p-0"
                      >
                        Retry
                      </Button>
                    </div>
                  ) : !bhutanId ? (
                    <p className="mt-3 text-sm text-muted-foreground">
                      Bhutan’s active Dzongkhags are unavailable.
                    </p>
                  ) : dzongkhagsQuery.isPending ? (
                    <p className="mt-3 text-sm text-muted-foreground">
                      Loading Dzongkhags…
                    </p>
                  ) : dzongkhagsQuery.isError ? (
                    <div role="alert" className="mt-3 text-sm text-destructive">
                      Could not load Dzongkhags.{" "}
                      <Button
                        type="button"
                        size="sm"
                        variant="link"
                        onClick={() => void dzongkhagsQuery.refetch()}
                        className="h-auto p-0"
                      >
                        Retry
                      </Button>
                    </div>
                  ) : (
                    <div className="mt-3 grid gap-2 sm:grid-cols-2">
                      {dzongkhagsQuery.data.data.map((dzongkhag) => {
                        const row = { id: dzongkhag.id, name: dzongkhag.name }
                        return (
                          <label
                            key={row.id}
                            className="flex items-center gap-2 rounded-md px-1 py-1 text-sm"
                          >
                            <Checkbox
                              checked={values.dzongkhagIds.includes(row.id)}
                              onCheckedChange={(checked) =>
                                toggleAudienceTarget(
                                  "dzongkhagIds",
                                  row,
                                  checked === true
                                )
                              }
                            />
                            {row.name}
                          </label>
                        )
                      })}
                      {dzongkhagsQuery.data.data.length === 0 && (
                        <p className="py-2 text-sm text-muted-foreground">
                          No Dzongkhags match your search.
                        </p>
                      )}
                    </div>
                  )}
                  {selectedDzongkhags.length > 0 && (
                    <div className="mt-3 flex flex-wrap gap-2 border-t pt-3">
                      {selectedDzongkhags.map((dzongkhag) => (
                        <Button
                          key={dzongkhag.id}
                          type="button"
                          variant="outline"
                          size="sm"
                          onClick={() =>
                            toggleAudienceTarget(
                              "dzongkhagIds",
                              dzongkhag,
                              false
                            )
                          }
                          className="gap-1"
                        >
                          {dzongkhag.name}
                          <X className="size-3.5" />
                        </Button>
                      ))}
                    </div>
                  )}
                </div>
                {fieldErrors.audience && (
                  <FieldError>{fieldErrors.audience}</FieldError>
                )}
                <div className="flex gap-2 rounded-lg border px-3 py-3 text-xs text-muted-foreground">
                  <Info className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
                  <p>
                    Volunteers belonging to any selected organization or located
                    in any selected Dzongkhag can view this event. Age and
                    gender requirements still determine who can register.
                  </p>
                </div>
              </>
            )}
          </div>
        )}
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
            Save as draft
          </Button>
          <div className="flex gap-2">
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
                setError("")
                setStep((current) => Math.max(0, current - 1))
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
            ) : (
              <Button
                type="button"
                disabled={
                  !access.can("events.publish") ||
                  saving ||
                  draftMutation.isPending ||
                  publishMutation.isPending ||
                  submissionPolicy.isPending ||
                  submissionPolicy.isError
                }
                onClick={() => void publish()}
                className="gap-2"
              >
                {submissionPolicy.data?.submission_mode === "APPROVAL_REQUIRED"
                  ? "Submit for approval"
                  : "Publish event"}
                <ArrowRight className="size-4" />
              </Button>
            )}
          </div>
        </div>
        {!access.can("events.publish") && step === steps.length - 1 && (
          <p className="mt-2 text-right text-xs text-muted-foreground">
            You can save this event as a draft, but need events.publish
            permission to submit it.
          </p>
        )}
      </section>
      {eventId && (
        <p className="mt-3 text-xs text-muted-foreground">
          Draft ID: {eventId}
        </p>
      )}
    </main>
  )
}
