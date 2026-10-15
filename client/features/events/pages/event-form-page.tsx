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
  Info,
  Save,
} from "lucide-react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { FieldError } from "@/components/ui/field"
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
import { cleanDescription } from "@/lib/description"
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
  const description = cleanDescription(values.description)
  const venue = cleanDescription(values.venueName)
  return {
    title: values.title.trim(),
    event_type_id: values.eventTypeId,
    description: description.text ? description.html : null,
    start_at: toIsoDateTime(values.startAt),
    end_at: toIsoDateTime(values.endAt),
    registration_closes_at: toIsoDateTime(values.registrationClosesAt),
    participation_format: values.participationFormat,
    venue_name: venue.text ? venue.html : null,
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
  const currentUser = useCurrentUser()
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

  if (initialId && eventQuery.data?.status === "REJECTED") {
    if (currentUser.isPending)
      return (
        <main className="mx-auto max-w-[1050px] p-5 text-sm text-muted-foreground">
          Checking event access…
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
      if (cleanDescription(values.description).text.length > 10000)
        errors.description = "Description must be 10,000 characters or fewer."
      else if (values.description.length > 20000)
        errors.description = "Description formatting is too long."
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
      const venueText = cleanDescription(values.venueName).text
      if (values.participationFormat !== "VIRTUAL" && !venueText)
        errors.location = "Enter a venue or meeting point."
      else if (venueText.length > 255)
        errors.location = "Venue name must be 255 characters or fewer."
      else if (values.venueName.length > 4000)
        errors.location = "Venue formatting is too long."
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
  const stepContext = {
    values,
    fieldErrors,
    update,
    options,
    addFiles,
    attachments,
    setAttachments,
    attachmentSize,
    canUpload,
    localDatePart,
    localTimePart,
    localDateString,
    firstAllowedEventDate,
    toggleId,
    search,
    setSearch,
    selectedOption,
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
        nativeButton={false}
        render={<Link href="/dashboard/events" />}
        className="mb-5 h-8 gap-2 bg-card"
      >
        <ArrowLeft className="size-4" /> Back
      </Button>
      <div className="mb-6">
        <h1 className="flex items-center gap-2 text-xl font-semibold">
          <CalendarDays className="size-5" />
          {initialRecord?.status === "REJECTED"
            ? "Revise event"
            : eventId
              ? "Edit event"
              : "Create event"}
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          {initialRecord?.status === "REJECTED"
            ? "Review the rejection reason, update the event, and resubmit it for approval."
            : "Enter the event details below. Save your progress as a draft and return later."}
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
            You can save this event, but need events.publish permission to
            submit it.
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
