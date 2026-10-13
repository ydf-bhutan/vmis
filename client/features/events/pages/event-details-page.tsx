"use client"

import Link from "next/link"
import Image from "next/image"
import { useState, type FormEvent } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { toast } from "sonner"
import {
  CalendarDays,
  ArrowLeft,
  Check,
  ChevronLeft,
  ChevronRight,
  Clock3,
  Download,
  FileImage,
  FileText,
  MapPin,
  Pencil,
  QrCode,
  Upload,
  UsersRound,
} from "lucide-react"

import {
  AlertDialog,
  AlertDialogBackdrop,
  AlertDialogDescription,
  AlertDialogPopup,
  AlertDialogPortal,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { Label } from "@/components/ui/label"
import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import {
  useEvent,
  useEventCalendar,
  useEventAttendanceQrs,
  useEventFeedback,
  useEventReport,
} from "@/features/events/hooks/use-events"
import {
  eventKeys,
  completeEvent,
  getEventAttachmentDownloadUrl,
  getEventReportAttachmentDownloadUrl,
  reviewEvent,
  saveEventReport,
} from "@/features/events/api/events-api"
import {
  uploadEventReportImage,
  validateEventReportImage,
} from "@/features/events/api/event-upload"
import { validateDownloadUrl } from "@/features/management/lib/workflow"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import type {
  EventCatalogItem,
  EventRecord,
  EventStatus,
} from "@/features/events/api/events-api"
import { EventParticipantsPage } from "@/features/events/pages/event-participants-page"

type EventDetailsTab =
  "details" | "participants" | "report" | "feedback" | "calendar"
type CalendarView = "day" | "week" | "month" | "year"

function dateKey(date: Date) {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, "0")
  const day = String(date.getDate()).padStart(2, "0")
  return `${year}-${month}-${day}`
}

function monthGridRange(month: Date) {
  const start = new Date(month.getFullYear(), month.getMonth(), 1)
  start.setDate(start.getDate() - start.getDay())
  const end = new Date(month.getFullYear(), month.getMonth() + 1, 1)
  end.setDate(end.getDate() + (6 - end.getDay()) + 1)
  return { start, end }
}

function calendarRangeForView(date: Date, view: CalendarView) {
  if (view === "year") {
    return {
      start: new Date(date.getFullYear(), 0, 1),
      end: new Date(date.getFullYear() + 1, 0, 1),
    }
  }
  if (view === "day") {
    const start = new Date(date.getFullYear(), date.getMonth(), date.getDate())
    const end = new Date(start)
    end.setDate(end.getDate() + 1)
    return { start, end }
  }
  if (view === "week") {
    const start = new Date(date.getFullYear(), date.getMonth(), date.getDate())
    start.setDate(start.getDate() - start.getDay())
    const end = new Date(start)
    end.setDate(end.getDate() + 7)
    return { start, end }
  }
  return monthGridRange(date)
}

function weekDays(date: Date) {
  const { start } = calendarRangeForView(date, "week")
  return Array.from({ length: 7 }, (_, index) => {
    const day = new Date(start)
    day.setDate(day.getDate() + index)
    return day
  })
}

function monthGridDays(month: Date) {
  const { start, end } = monthGridRange(month)
  const days: Date[] = []
  for (
    const cursor = new Date(start);
    cursor < end;
    cursor.setDate(cursor.getDate() + 1)
  ) {
    days.push(new Date(cursor))
  }
  return days
}

function formatDate(value: string | null) {
  if (!value) return "Not scheduled"
  const date = new Date(value)
  return Number.isNaN(date.getTime())
    ? "Not scheduled"
    : date.toLocaleString(undefined, {
        dateStyle: "medium",
        timeStyle: "short",
      })
}
function label(value: string) {
  return value.charAt(0) + value.slice(1).toLowerCase().replaceAll("_", " ")
}
function eventStatusLabel(status: EventStatus) {
  return status === "PENDING_APPROVAL" ? "Awaiting approval" : label(status)
}
function eventStatusClass(status: EventStatus) {
  if (status === "OPEN") return "border-border bg-background text-foreground"
  if (status === "FULL")
    return "border-amber-200 bg-amber-100 text-amber-700 dark:border-amber-900 dark:bg-amber-950 dark:text-amber-300"
  if (status === "COMPLETED" || status === "ARCHIVED")
    return "border-transparent bg-muted text-muted-foreground"
  if (status === "PENDING_APPROVAL")
    return "border-amber-200 bg-amber-100 text-amber-700 dark:border-amber-900 dark:bg-amber-950 dark:text-amber-300"
  if (status === "REJECTED" || status === "CANCELLED")
    return "border-red-200 bg-red-100 text-red-700 dark:border-red-900 dark:bg-red-950 dark:text-red-300"
  return "border-border bg-muted/50 text-muted-foreground"
}
function approvalStatusClass(status: EventRecord["approval_status"]) {
  if (status === "APPROVED")
    return "border-emerald-200 bg-emerald-100 text-emerald-700 dark:border-emerald-900 dark:bg-emerald-950 dark:text-emerald-300"
  if (status === "PENDING")
    return "border-amber-200 bg-amber-100 text-amber-700 dark:border-amber-900 dark:bg-amber-950 dark:text-amber-300"
  if (status === "REJECTED")
    return "border-red-200 bg-red-100 text-red-700 dark:border-red-900 dark:bg-red-950 dark:text-red-300"
  return "border-border bg-muted/50 text-muted-foreground"
}
function CatalogBadges({ items }: { items: EventCatalogItem[] }) {
  if (!items.length)
    return <span className="text-sm text-muted-foreground">None selected</span>
  return (
    <div className="flex flex-wrap gap-2">
      {items.map((item) => (
        <Badge key={item.id} variant="secondary">
          {item.name}
        </Badge>
      ))}
    </div>
  )
}

export function EventDetailsPage({ eventId }: { eventId: string }) {
  return (
    <PermissionGate permissions="events.read">
      <EventDetailsContent eventId={eventId} />
    </PermissionGate>
  )
}

function EventDetailsContent({ eventId }: { eventId: string }) {
  const access = usePermissions()
  const queryClient = useQueryClient()
  const [activeTab, setActiveTab] = useState<EventDetailsTab>("details")
  const [calendarMonth, setCalendarMonth] = useState(
    () => new Date(new Date().getFullYear(), new Date().getMonth(), 1)
  )
  const [calendarDate, setCalendarDate] = useState(() => dateKey(new Date()))
  const [calendarView, setCalendarView] = useState<CalendarView>("month")
  const [calendarSearch, setCalendarSearch] = useState("")
  const [calendarStatus, setCalendarStatus] = useState("ALL")
  const [rejectOpen, setRejectOpen] = useState(false)
  const [completeOpen, setCompleteOpen] = useState(false)
  const [reviewComment, setReviewComment] = useState("")
  const [reviewError, setReviewError] = useState("")
  const [downloadingAttachmentId, setDownloadingAttachmentId] = useState<
    string | null
  >(null)
  const query = useEvent(eventId)
  const event = query.data
  const currentUser = useCurrentUser()
  const reportAvailable =
    event?.status === "COMPLETED" ||
    (event?.status === "ARCHIVED" && event.cancelled_at === null)
  const reportQuery = useEventReport(
    eventId,
    currentUser.data?.id,
    Boolean(reportAvailable)
  )
  const [reportSummary, setReportSummary] = useState<string | null>(null)
  const [reportResults, setReportResults] = useState<string | null>(null)
  const [reportSummaryError, setReportSummaryError] = useState("")
  const [reportResultsError, setReportResultsError] = useState("")
  const [reportError, setReportError] = useState("")
  const [evidenceFiles, setEvidenceFiles] = useState<File[]>([])
  const [downloadingReportFileId, setDownloadingReportFileId] = useState<
    string | null
  >(null)
  const feedbackAvailable =
    (event?.status === "COMPLETED" || event?.status === "ARCHIVED") &&
    event.cancelled_at === null
  const [feedbackPage, setFeedbackPage] = useState(1)
  const feedbackQuery = useEventFeedback(
    eventId,
    currentUser.data?.id,
    feedbackPage,
    Boolean(feedbackAvailable)
  )
  const attendanceQrs = useEventAttendanceQrs(
    eventId,
    currentUser.data?.id,
    event?.status === "OPEN" ||
      event?.status === "FULL" ||
      event?.status === "COMPLETED"
  )
  const calendarRange = calendarRangeForView(
    new Date(`${calendarDate}T00:00:00`),
    calendarView
  )
  const calendarQuery = useEventCalendar(
    {
      range_start: calendarRange.start.toISOString(),
      range_end: calendarRange.end.toISOString(),
    },
    activeTab === "calendar"
  )
  const calendarEvents = calendarQuery.data ?? []
  const filteredCalendarEvents = calendarEvents.filter((item) => {
    const search = calendarSearch.trim().toLocaleLowerCase()
    const matchesSearch =
      !search ||
      [item.title, item.venue_name ?? "", item.event_type_name]
        .join(" ")
        .toLocaleLowerCase()
        .includes(search)
    return (
      matchesSearch &&
      (calendarStatus === "ALL" || item.status === calendarStatus)
    )
  })
  function eventsOnCalendarDate(date: Date) {
    const key = dateKey(date)
    return filteredCalendarEvents.filter((item) => {
      if (!item.start_at) return false
      const start = dateKey(new Date(item.start_at))
      const end = dateKey(new Date(item.end_at ?? item.start_at))
      return start <= key && end >= key
    })
  }
  const selectedCalendarEvents = filteredCalendarEvents.filter((item) => {
    if (!item.start_at) return false
    const startsOn = dateKey(new Date(item.start_at))
    const endsOn = dateKey(new Date(item.end_at ?? item.start_at))
    return startsOn <= calendarDate && endsOn >= calendarDate
  })
  const calendarDays = monthGridDays(calendarMonth)
  const selectedDate = new Date(`${calendarDate}T00:00:00`)
  const calendarWeekDays = weekDays(selectedDate)
  const reportSummaryValue =
    reportSummary ?? reportQuery.data?.event_summary ?? ""
  const reportResultsValue =
    reportResults ?? reportQuery.data?.results_challenges ?? ""
  const canSubmitReport = Boolean(
    event &&
    access.can("events.update") &&
    (currentUser.data?.id === event.created_by_user_id ||
      access.can("events.archive"))
  )
  const canMarkComplete = Boolean(
    event &&
    ["OPEN", "FULL"].includes(event.status) &&
    access.can("events.update") &&
    (currentUser.data?.id === event.created_by_user_id ||
      access.can("events.archive"))
  )
  const canEdit =
    event &&
    (event.status === "DRAFT" || event.status === "REJECTED") &&
    access.can("events.update")
  const status = (event?.status ?? "DRAFT") as EventStatus
  const reviewMutation = useMutation({
    mutationFn: (decision: "APPROVE" | "REJECT") =>
      reviewEvent(eventId, {
        decision,
        ...(decision === "REJECT" ? { comment: reviewComment.trim() } : {}),
      }),
    onSuccess: async (_result, decision) => {
      setRejectOpen(false)
      setReviewComment("")
      setReviewError("")
      toast.success(
        decision === "APPROVE"
          ? "Event approved and published."
          : "Event rejected."
      )
      await queryClient.invalidateQueries({ queryKey: eventKeys.all })
    },
    onError: (error) =>
      toast.error(
        error instanceof Error
          ? error.message
          : "Could not save the event review."
      ),
  })
  const reportMutation = useMutation({
    mutationFn: async () => {
      const uploadedIds: string[] = []
      for (const file of evidenceFiles)
        uploadedIds.push(await uploadEventReportImage(file))
      return saveEventReport(eventId, {
        event_summary: reportSummaryValue.trim(),
        results_challenges: reportResultsValue.trim(),
        attachment_file_ids: [
          ...(reportQuery.data?.attachments.map((file) => file.id) ?? []),
          ...uploadedIds,
        ],
      })
    },
    onSuccess: async (saved) => {
      setReportSummary(saved.event_summary)
      setReportResults(saved.results_challenges)
      setEvidenceFiles([])
      setReportError("")
      toast.success("Event report submitted.")
      await queryClient.invalidateQueries({
        queryKey: eventKeys.report(
          eventId,
          currentUser.data?.id ?? "signed-out"
        ),
      })
    },
    onError: (error) => {
      setReportError(
        error instanceof Error ? error.message : "Could not submit the report."
      )
    },
  })
  const completeMutation = useMutation({
    mutationFn: () => completeEvent(eventId),
    onSuccess: async () => {
      setCompleteOpen(false)
      toast.success("Event marked as completed.")
      await queryClient.invalidateQueries({ queryKey: eventKeys.all })
      await queryClient.invalidateQueries({
        queryKey: eventKeys.report(
          eventId,
          currentUser.data?.id ?? "signed-out"
        ),
      })
    },
    onError: (error) =>
      toast.error(
        error instanceof Error
          ? error.message
          : "Could not mark the event as completed."
      ),
  })

  async function downloadAttachment(fileId: string) {
    const tab = window.open("about:blank", "_blank")
    if (!tab) {
      toast.error("Allow pop-ups to download this attachment.")
      return
    }
    tab.opener = null
    setDownloadingAttachmentId(fileId)
    try {
      const result = await getEventAttachmentDownloadUrl(eventId, fileId)
      tab.location.href = validateDownloadUrl(result.download_url)
    } catch (error) {
      tab.close()
      toast.error(
        error instanceof Error
          ? error.message
          : "Could not download this attachment."
      )
    } finally {
      setDownloadingAttachmentId(null)
    }
  }

  async function downloadReportAttachment(fileId: string) {
    const tab = window.open("about:blank", "_blank")
    if (!tab) {
      toast.error("Allow pop-ups to download this image.")
      return
    }
    tab.opener = null
    setDownloadingReportFileId(fileId)
    try {
      const result = await getEventReportAttachmentDownloadUrl(eventId, fileId)
      tab.location.href = validateDownloadUrl(result.download_url)
    } catch (error) {
      tab.close()
      toast.error(
        error instanceof Error
          ? error.message
          : "Could not download this image."
      )
    } finally {
      setDownloadingReportFileId(null)
    }
  }

  function submitReport(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const summaryError = reportSummaryValue.trim()
      ? ""
      : "Describe what happened during the event."
    const resultsError = reportResultsValue.trim()
      ? ""
      : "Describe the event results and challenges."
    setReportSummaryError(summaryError)
    setReportResultsError(resultsError)
    setReportError("")
    if (summaryError || resultsError) return
    reportMutation.mutate()
  }

  function submitRejection() {
    const comment = reviewComment.trim()
    if (comment.length < 3) {
      setReviewError("Enter a review reason with at least 3 characters.")
      return
    }
    reviewMutation.mutate("REJECT")
  }

  function navigateCalendar(amount: number) {
    const next = new Date(selectedDate)
    if (calendarView === "year") next.setFullYear(next.getFullYear() + amount)
    else if (calendarView === "month") next.setMonth(next.getMonth() + amount)
    else if (calendarView === "week") next.setDate(next.getDate() + amount * 7)
    else next.setDate(next.getDate() + amount)
    setCalendarDate(dateKey(next))
    setCalendarMonth(new Date(next.getFullYear(), next.getMonth(), 1))
  }

  function selectCalendarDate(date: Date) {
    setCalendarDate(dateKey(date))
    setCalendarMonth(new Date(date.getFullYear(), date.getMonth(), 1))
  }

  if (query.isPending)
    return (
      <main className="mx-auto max-w-5xl space-y-4 p-5 sm:p-8">
        <Skeleton className="h-10 w-72" />
        <Skeleton className="h-56 w-full" />
        <Skeleton className="h-48 w-full" />
      </main>
    )
  if (query.isError || !event)
    return (
      <main className="mx-auto max-w-5xl p-5 sm:p-8">
        <p className="font-medium">Could not load this event.</p>
        <p className="mt-1 text-sm text-muted-foreground">
          {query.error instanceof Error
            ? query.error.message
            : "The event may have been removed or you may not have access."}
        </p>
        <Button
          variant="outline"
          nativeButton={false}
          render={<Link href="/dashboard/events" />}
          className="mt-4"
        >
          <ArrowLeft className="mr-2 size-4" />
          Back to events
        </Button>
      </main>
    )

  return (
    <main
      className={`mx-auto w-full space-y-5 p-5 sm:p-7 lg:p-8 ${activeTab === "participants" || activeTab === "calendar" ? "max-w-none" : "max-w-5xl"}`}
    >
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <Button
            variant="outline"
            nativeButton={false}
            render={<Link href="/dashboard/events" />}
            className="mb-4 h-8"
          >
            <ArrowLeft className="mr-2 size-4" />
            Back to events
          </Button>
          <h1 className="text-2xl font-semibold">{event.title}</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            {event.event_type_name}
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Badge variant="outline" className={eventStatusClass(status)}>
            {eventStatusLabel(status)}
          </Badge>
          <Badge
            variant="outline"
            className={approvalStatusClass(event.approval_status)}
          >
            {event.approval_status === "NOT_SUBMITTED"
              ? ["OPEN", "FULL"].includes(event.status)
                ? "Not required"
                : "Not submitted"
              : label(event.approval_status)}
          </Badge>
          {canMarkComplete && (
            <Button
              variant="outline"
              disabled={completeMutation.isPending}
              onClick={() => setCompleteOpen(true)}
              className="gap-2"
            >
              <Check className="size-4" />
              Mark as completed
            </Button>
          )}
          {canEdit && (
            <Button
              nativeButton={false}
              render={<Link href={`/dashboard/events/${event.id}/edit`} />}
              className="gap-2"
            >
              <Pencil className="size-4" />
              Edit draft
            </Button>
          )}
        </div>
      </div>

      <Tabs
        value={activeTab}
        onValueChange={(value) => setActiveTab(value as EventDetailsTab)}
        className="gap-4"
      >
        <TabsList className="h-auto max-w-full flex-wrap justify-start gap-1 overflow-visible">
          <TabsTrigger value="details">Details</TabsTrigger>
          <TabsTrigger value="participants">Participants</TabsTrigger>
          <TabsTrigger value="report">Report</TabsTrigger>
          <TabsTrigger value="feedback">Feedback</TabsTrigger>
          <TabsTrigger value="calendar">Calendar</TabsTrigger>
        </TabsList>
        <TabsContent value="details" className="space-y-5">
          <div className="grid gap-4 md:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <CalendarDays className="size-4" />
                  Schedule
                </CardTitle>
              </CardHeader>
              <CardContent className="grid gap-4 sm:grid-cols-2">
                <div>
                  <p className="text-xs text-muted-foreground">Starts</p>
                  <p className="mt-1">{formatDate(event.start_at)}</p>
                </div>
                <div>
                  <p className="text-xs text-muted-foreground">Ends</p>
                  <p className="mt-1">{formatDate(event.end_at)}</p>
                </div>
                <div>
                  <p className="text-xs text-muted-foreground">
                    Registration deadline
                  </p>
                  <p className="mt-1">
                    {formatDate(event.registration_closes_at)}
                  </p>
                </div>
                <div>
                  <p className="text-xs text-muted-foreground">Format</p>
                  <p className="mt-1">{label(event.participation_format)}</p>
                </div>
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <MapPin className="size-4" />
                  Location
                </CardTitle>
              </CardHeader>
              <CardContent>
                <p>
                  {event.venue_name ||
                    (event.participation_format === "VIRTUAL"
                      ? "Online"
                      : "Not provided")}
                </p>
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <UsersRound className="size-4" />
                  Volunteer requirements
                </CardTitle>
              </CardHeader>
              <CardContent className="grid gap-4 sm:grid-cols-2">
                <div>
                  <p className="text-xs text-muted-foreground">
                    Volunteer capacity
                  </p>
                  <p className="mt-1">{event.capacity ?? "Not specified"}</p>
                </div>
                <div>
                  <p className="text-xs text-muted-foreground">
                    Eligible gender
                  </p>
                  <p className="mt-1">{label(event.allowed_gender)}</p>
                </div>
                <div>
                  <p className="text-xs text-muted-foreground">Age range</p>
                  <p className="mt-1">
                    {event.min_age ?? "No minimum"} –{" "}
                    {event.max_age ?? "No maximum"}
                  </p>
                </div>
                <div>
                  <p className="text-xs text-muted-foreground">Allowance</p>
                  <p className="mt-1">
                    {event.allowance_provided
                      ? event.allowance_amount !== null &&
                        event.allowance_payment_basis
                        ? `Nu. ${Number(event.allowance_amount).toLocaleString()} ${
                            {
                              FIXED_AMOUNT: "fixed amount",
                              PER_DAY: "per day",
                              PER_HOUR: "per hour",
                            }[event.allowance_payment_basis]
                          }`
                        : "Provided"
                      : "Not provided"}
                  </p>
                </div>
                <div className="sm:col-span-2">
                  <p className="mb-2 text-xs text-muted-foreground">
                    Required skills
                  </p>
                  <CatalogBadges items={event.required_skills} />
                </div>
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>Impact alignment</CardTitle>
                <CardDescription>
                  Frameworks connected to this event.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div>
                  <p className="mb-2 text-xs text-muted-foreground">
                    Focus areas
                  </p>
                  <CatalogBadges items={event.focus_areas} />
                </div>
                <div>
                  <p className="mb-2 text-xs text-muted-foreground">
                    Sustainable Development Goals
                  </p>
                  <CatalogBadges items={event.sdgs} />
                </div>
                <div>
                  <p className="mb-2 text-xs text-muted-foreground">
                    GNH pillars
                  </p>
                  <CatalogBadges items={event.gnh_pillars} />
                </div>
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader>
              <CardTitle>Description</CardTitle>
            </CardHeader>
            <CardContent>
              <p className="whitespace-pre-wrap">
                {event.description || "No description provided."}
              </p>
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Clock3 className="size-4" />
                Audience and approval
              </CardTitle>
            </CardHeader>
            <CardContent className="grid gap-4 sm:grid-cols-2">
              <div>
                <p className="text-xs text-muted-foreground">Visibility</p>
                <p className="mt-1">
                  {event.visibility_scope === "ALL_VOLUNTEERS"
                    ? "All volunteers"
                    : "Restricted"}
                </p>
              </div>
              {event.visibility_scope === "RESTRICTED" && (
                <>
                  <div>
                    <p className="text-xs text-muted-foreground">
                      Selected organizations
                    </p>
                    <p className="mt-1">
                      {event.audience_organizations
                        .map((item) => item.name)
                        .join(", ") || "None"}
                    </p>
                  </div>
                  <div>
                    <p className="text-xs text-muted-foreground">
                      Selected Dzongkhags
                    </p>
                    <p className="mt-1">
                      {event.audience_dzongkhags
                        .map((item) => item.name)
                        .join(", ") || "None"}
                    </p>
                  </div>
                </>
              )}
              <div>
                <p className="text-xs text-muted-foreground">Approval</p>
                <Badge
                  variant="outline"
                  className={`mt-1 ${approvalStatusClass(event.approval_status)}`}
                >
                  {event.approval_status === "NOT_SUBMITTED"
                    ? ["OPEN", "FULL"].includes(event.status)
                      ? "Not required"
                      : "Not submitted"
                    : label(event.approval_status)}
                </Badge>
              </div>
              {event.approval_comment && (
                <div className="sm:col-span-2">
                  <p className="text-xs text-muted-foreground">
                    Review comment
                  </p>
                  <p className="mt-1">{event.approval_comment}</p>
                </div>
              )}
              {event.cancellation_reason && (
                <div className="sm:col-span-2">
                  <p className="text-xs text-muted-foreground">
                    Cancellation reason
                  </p>
                  <p className="mt-1">{event.cancellation_reason}</p>
                </div>
              )}
            </CardContent>
          </Card>
          {event.status === "PENDING_APPROVAL" &&
            access.can("events.approve") && (
              <Card>
                <CardHeader>
                  <CardTitle>Event review</CardTitle>
                  <CardDescription>
                    Review the submitted event and approve it for publication or
                    return it to the organiser with a reason.
                  </CardDescription>
                </CardHeader>
                <CardContent className="flex flex-wrap justify-end gap-2">
                  <Button
                    disabled={reviewMutation.isPending}
                    onClick={() => reviewMutation.mutate("APPROVE")}
                  >
                    Approve event
                  </Button>
                  <Button
                    variant="destructive"
                    disabled={reviewMutation.isPending}
                    onClick={() => {
                      setReviewComment("")
                      setReviewError("")
                      setRejectOpen(true)
                    }}
                  >
                    Reject with reason
                  </Button>
                </CardContent>
              </Card>
            )}
          {(["OPEN", "FULL", "COMPLETED"] as EventStatus[]).includes(
            event.status
          ) && (
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <QrCode className="size-4" />
                  Attendance QR codes
                </CardTitle>
                <CardDescription>
                  Event-specific codes for volunteer check-in and check-out.
                </CardDescription>
              </CardHeader>
              <CardContent>
                {attendanceQrs.isPending ? (
                  <div className="grid gap-4 sm:grid-cols-2">
                    <Skeleton className="h-64 w-full" />
                    <Skeleton className="h-64 w-full" />
                  </div>
                ) : attendanceQrs.isError ? (
                  <p className="text-sm text-destructive">
                    Could not load attendance QR codes.{" "}
                    {attendanceQrs.error.message}
                  </p>
                ) : attendanceQrs.data ? (
                  <div className="grid gap-4 sm:grid-cols-2">
                    {(
                      [
                        ["Check-in", attendanceQrs.data.check_in],
                        ["Check-out", attendanceQrs.data.check_out],
                      ] as const
                    ).map(([name, code]) => (
                      <div
                        key={name}
                        className="flex flex-col items-center gap-3 rounded-lg border p-4 text-center"
                      >
                        <h3 className="font-medium">{name}</h3>
                        <Image
                          src={code.image_data_url}
                          alt={`${name} QR code for ${event.title}`}
                          width={220}
                          height={220}
                          unoptimized
                          className="size-56 max-w-full"
                        />
                        <Button
                          variant="outline"
                          nativeButton={false}
                          render={
                            <a
                              href={code.image_data_url}
                              download={`event-${event.id}-${name.toLowerCase()}.png`}
                            />
                          }
                          className="gap-2"
                        >
                          <Download className="size-4" />
                          Download {name} QR
                        </Button>
                      </div>
                    ))}
                  </div>
                ) : null}
              </CardContent>
            </Card>
          )}
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <FileText className="size-4" />
                Attachments
              </CardTitle>
            </CardHeader>
            <CardContent>
              {event.attachments.length ? (
                <ul className="space-y-2">
                  {event.attachments.map((file) => (
                    <li
                      key={file.id}
                      className="flex flex-wrap items-center justify-between gap-3 rounded-md border p-3 text-sm"
                    >
                      <span>
                        {file.original_filename}{" "}
                        <span className="text-muted-foreground">
                          ({Math.ceil((file.size_bytes ?? 0) / 1024)} KB)
                        </span>
                      </span>
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={downloadingAttachmentId === file.id}
                        onClick={() => void downloadAttachment(file.id)}
                        className="gap-2"
                      >
                        <Download className="size-4" />
                        {downloadingAttachmentId === file.id
                          ? "Preparing…"
                          : "Download"}
                      </Button>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-muted-foreground">No attachments.</p>
              )}
            </CardContent>
          </Card>
        </TabsContent>
        <TabsContent value="participants">
          <EventParticipantsPage eventId={eventId} embedded />
        </TabsContent>
        <TabsContent value="report" className="space-y-5">
          {reportAvailable ? (
            <Card id="event-report" className="scroll-mt-6">
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <FileText className="size-4" />
                  Event report
                </CardTitle>
                <CardDescription>
                  Record what happened, the results achieved, and any
                  challenges.
                </CardDescription>
              </CardHeader>
              <CardContent>
                {reportQuery.isPending ? (
                  <Skeleton className="h-56 w-full" />
                ) : reportQuery.isError ? (
                  <div role="alert" className="space-y-3">
                    <p className="text-sm text-destructive">
                      Could not load the event report.{" "}
                      {reportQuery.error.message}
                    </p>
                    <Button
                      variant="outline"
                      onClick={() => void reportQuery.refetch()}
                    >
                      Retry
                    </Button>
                  </div>
                ) : (
                  <>
                    {reportQuery.data && (
                      <div className="mb-5 rounded-lg border bg-muted/30 p-4">
                        <p className="text-sm text-muted-foreground">
                          Last submitted{" "}
                          {formatDate(reportQuery.data.submitted_at)}
                        </p>
                        {reportQuery.data.attachments.length > 0 && (
                          <ul className="mt-3 space-y-2">
                            {reportQuery.data.attachments.map((file) => (
                              <li
                                key={file.id}
                                className="flex flex-wrap items-center justify-between gap-3 rounded-md border bg-background p-3 text-sm"
                              >
                                <span className="flex items-center gap-2">
                                  <FileImage className="size-4 text-muted-foreground" />
                                  {file.original_filename}
                                </span>
                                <Button
                                  type="button"
                                  size="sm"
                                  variant="outline"
                                  disabled={downloadingReportFileId === file.id}
                                  onClick={() =>
                                    void downloadReportAttachment(file.id)
                                  }
                                  className="gap-2"
                                >
                                  <Download className="size-4" />
                                  {downloadingReportFileId === file.id
                                    ? "Preparing…"
                                    : "Download"}
                                </Button>
                              </li>
                            ))}
                          </ul>
                        )}
                      </div>
                    )}
                    {canSubmitReport ? (
                      <form onSubmit={submitReport} className="space-y-5">
                        <div className="space-y-2">
                          <Label htmlFor="event-report-summary">
                            Event Summary{" "}
                            <span className="text-destructive">*</span>
                          </Label>
                          <Textarea
                            id="event-report-summary"
                            value={reportSummaryValue}
                            maxLength={10000}
                            rows={5}
                            aria-invalid={Boolean(reportSummaryError)}
                            aria-describedby={
                              reportSummaryError
                                ? "event-report-summary-error"
                                : undefined
                            }
                            placeholder="Briefly describe what happened during the event."
                            onChange={(change) => {
                              setReportSummary(change.target.value)
                              setReportSummaryError("")
                            }}
                          />
                          {reportSummaryError && (
                            <p
                              id="event-report-summary-error"
                              role="alert"
                              className="text-sm text-destructive"
                            >
                              {reportSummaryError}
                            </p>
                          )}
                        </div>
                        <div className="space-y-2">
                          <Label htmlFor="event-report-results">
                            Results &amp; Challenges{" "}
                            <span className="text-destructive">*</span>
                          </Label>
                          <Textarea
                            id="event-report-results"
                            value={reportResultsValue}
                            maxLength={10000}
                            rows={5}
                            aria-invalid={Boolean(reportResultsError)}
                            aria-describedby={
                              reportResultsError
                                ? "event-report-results-error"
                                : undefined
                            }
                            placeholder="Describe the results achieved, challenges encountered, and lessons learned."
                            onChange={(change) => {
                              setReportResults(change.target.value)
                              setReportResultsError("")
                            }}
                          />
                          {reportResultsError && (
                            <p
                              id="event-report-results-error"
                              role="alert"
                              className="text-sm text-destructive"
                            >
                              {reportResultsError}
                            </p>
                          )}
                        </div>
                        <div className="space-y-2">
                          <Label htmlFor="event-report-evidence">
                            Evidence / Supporting Documents
                          </Label>
                          <div className="rounded-xl border border-dashed bg-muted/10 p-5 text-center sm:p-7">
                            <Upload className="mx-auto mb-3 size-6 text-muted-foreground" />
                            <p className="text-sm">
                              <span className="font-medium text-primary">
                                Upload image files
                              </span>{" "}
                              or choose files below
                            </p>
                            <p className="mt-1 text-xs text-muted-foreground">
                              PNG or JPEG, up to 5 MB each, 10 images maximum
                            </p>
                            <Input
                              id="event-report-evidence"
                              type="file"
                              accept="image/png,image/jpeg,.png,.jpg,.jpeg"
                              multiple
                              disabled={
                                reportMutation.isPending ||
                                !access.can("files.upload")
                              }
                              className="mx-auto mt-4 max-w-sm bg-card"
                              onChange={(change) => {
                                const selected = Array.from(
                                  change.target.files ?? []
                                )
                                const errors = selected
                                  .map(validateEventReportImage)
                                  .filter(Boolean)
                                if (errors.length) {
                                  setReportError(
                                    errors[0] ?? "Choose a PNG or JPEG image."
                                  )
                                  change.target.value = ""
                                  return
                                }
                                setReportError("")
                                const currentCount =
                                  reportQuery.data?.attachments.length ?? 0
                                if (
                                  currentCount +
                                    evidenceFiles.length +
                                    selected.length >
                                  10
                                ) {
                                  setReportError(
                                    "Attach no more than 10 images."
                                  )
                                  change.target.value = ""
                                  return
                                }
                                setEvidenceFiles((current) => [
                                  ...current,
                                  ...selected,
                                ])
                                change.target.value = ""
                              }}
                            />
                          </div>
                          {!access.can("files.upload") && (
                            <p className="text-xs text-muted-foreground">
                              File upload permission is required to attach
                              evidence.
                            </p>
                          )}
                          {evidenceFiles.length > 0 && (
                            <ul className="space-y-2">
                              {evidenceFiles.map((file, index) => (
                                <li
                                  key={`${file.name}-${file.lastModified}-${index}`}
                                  className="flex items-center justify-between gap-3 rounded-md border px-3 py-2 text-sm"
                                >
                                  <span className="truncate">{file.name}</span>
                                  <Button
                                    type="button"
                                    variant="ghost"
                                    size="sm"
                                    disabled={reportMutation.isPending}
                                    onClick={() =>
                                      setEvidenceFiles((current) =>
                                        current.filter(
                                          (_, item) => item !== index
                                        )
                                      )
                                    }
                                  >
                                    Remove
                                  </Button>
                                </li>
                              ))}
                            </ul>
                          )}
                        </div>
                        {reportError && (
                          <p role="alert" className="text-sm text-destructive">
                            {reportError}
                          </p>
                        )}
                        <div className="flex justify-end border-t pt-4">
                          <Button
                            type="submit"
                            disabled={reportMutation.isPending}
                            className="gap-2"
                          >
                            {reportMutation.isPending
                              ? "Submitting…"
                              : reportQuery.data
                                ? "Update report"
                                : "Submit report"}
                          </Button>
                        </div>
                      </form>
                    ) : reportQuery.data ? (
                      <div className="space-y-5">
                        <div className="space-y-2">
                          <h3 className="font-medium">Event Summary</h3>
                          <p className="text-sm whitespace-pre-wrap">
                            {reportQuery.data.event_summary}
                          </p>
                        </div>
                        <div className="space-y-2">
                          <h3 className="font-medium">
                            Results &amp; Challenges
                          </h3>
                          <p className="text-sm whitespace-pre-wrap">
                            {reportQuery.data.results_challenges}
                          </p>
                        </div>
                      </div>
                    ) : (
                      <p className="text-sm text-muted-foreground">
                        The event organizer can submit the report after
                        completing the event.
                      </p>
                    )}
                  </>
                )}
              </CardContent>
            </Card>
          ) : (
            <Card>
              <CardHeader>
                <CardTitle>Event report</CardTitle>
                <CardDescription>
                  Reports become available after the event is completed.
                </CardDescription>
              </CardHeader>
            </Card>
          )}
        </TabsContent>
        <TabsContent value="feedback" className="space-y-5">
          {feedbackAvailable ? (
            <Card id="event-feedback" className="scroll-mt-6">
              <CardHeader>
                <CardTitle>Volunteer feedback</CardTitle>
                <CardDescription>
                  Feedback submitted by volunteers marked present at this event.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-3">
                {feedbackQuery.isPending ? (
                  <Skeleton className="h-24 w-full" />
                ) : feedbackQuery.isError ? (
                  <div role="alert" className="space-y-3">
                    <p className="text-sm text-destructive">
                      Could not load event feedback.{" "}
                      {feedbackQuery.error.message}
                    </p>
                    <Button
                      variant="outline"
                      onClick={() => void feedbackQuery.refetch()}
                    >
                      Retry
                    </Button>
                  </div>
                ) : feedbackQuery.data.data.length ? (
                  <>
                    {feedbackQuery.data.data.map((feedback) => (
                      <article
                        key={feedback.id}
                        className="rounded-xl border bg-card p-4"
                      >
                        <div className="flex flex-wrap items-baseline justify-between gap-2">
                          <h3 className="font-medium">
                            {feedback.volunteer_name}
                          </h3>
                          <time
                            className="text-xs text-muted-foreground"
                            dateTime={feedback.submitted_at}
                          >
                            {formatDate(feedback.submitted_at)}
                          </time>
                        </div>
                        <p className="mt-3 text-sm whitespace-pre-wrap">
                          {feedback.content}
                        </p>
                      </article>
                    ))}
                    {feedbackQuery.data.meta.total_items > 20 && (
                      <div className="flex justify-end gap-2 pt-2">
                        <Button
                          variant="outline"
                          disabled={feedbackPage <= 1}
                          onClick={() => setFeedbackPage((page) => page - 1)}
                        >
                          Previous
                        </Button>
                        <Button
                          variant="outline"
                          disabled={!feedbackQuery.data.meta.has_next}
                          onClick={() => setFeedbackPage((page) => page + 1)}
                        >
                          Next
                        </Button>
                      </div>
                    )}
                  </>
                ) : (
                  <p className="rounded-xl border p-5 text-sm text-muted-foreground">
                    No volunteer feedback has been submitted for this event yet.
                  </p>
                )}
              </CardContent>
            </Card>
          ) : (
            <Card>
              <CardHeader>
                <CardTitle>Volunteer feedback</CardTitle>
                <CardDescription>
                  Feedback will appear after the event is completed and
                  volunteers have submitted their responses.
                </CardDescription>
              </CardHeader>
            </Card>
          )}
        </TabsContent>
        <TabsContent value="calendar" className="space-y-4">
          <section aria-label="Event calendar" className="space-y-4">
            <div>
              <div>
                <h2 className="text-lg font-semibold">Event Calendar</h2>
                <p className="text-sm text-muted-foreground">
                  Browse visible events by month and select a date to see its
                  schedule.
                </p>
              </div>
            </div>
            <Card>
              <CardHeader className="p-4">
                <div className="flex w-full min-w-0 flex-nowrap items-center gap-1.5 sm:gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    className="shrink-0 px-2 sm:px-3"
                    onClick={() => {
                      const today = new Date()
                      setCalendarMonth(
                        new Date(today.getFullYear(), today.getMonth(), 1)
                      )
                      setCalendarDate(dateKey(today))
                    }}
                  >
                    Today
                  </Button>
                  <Button
                    variant="ghost"
                    size="icon"
                    className="size-8 shrink-0"
                    aria-label={`Previous ${calendarView}`}
                    onClick={() => navigateCalendar(-1)}
                  >
                    <ChevronLeft className="size-4" />
                  </Button>
                  <Button
                    variant="ghost"
                    size="icon"
                    className="size-8 shrink-0"
                    aria-label={`Next ${calendarView}`}
                    onClick={() => navigateCalendar(1)}
                  >
                    <ChevronRight className="size-4" />
                  </Button>
                  <CardTitle className="min-w-0 flex-1 truncate text-sm sm:text-base">
                    {calendarView === "year"
                      ? selectedDate.getFullYear()
                      : calendarView === "day"
                        ? selectedDate.toLocaleDateString(undefined, {
                            dateStyle: "full",
                          })
                        : calendarView === "week"
                          ? `${calendarWeekDays[0].toLocaleDateString(undefined, { month: "short", day: "numeric" })} – ${calendarWeekDays[6].toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" })}`
                          : calendarMonth.toLocaleDateString(undefined, {
                              month: "long",
                              year: "numeric",
                            })}
                  </CardTitle>
                  <Select
                    value={calendarView}
                    onValueChange={(value) =>
                      setCalendarView((value ?? "month") as CalendarView)
                    }
                  >
                    <SelectTrigger
                      className="w-24 shrink-0 sm:w-36"
                      aria-label="Calendar view"
                    >
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="day">Day</SelectItem>
                      <SelectItem value="week">Week</SelectItem>
                      <SelectItem value="month">Month</SelectItem>
                      <SelectItem value="year">Year</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              </CardHeader>
              <CardContent>
                {calendarQuery.isPending ? (
                  <div className="grid grid-cols-7 gap-2">
                    {Array.from({ length: 35 }, (_, index) => (
                      <Skeleton key={index} className="h-20 w-full" />
                    ))}
                  </div>
                ) : calendarQuery.isError ? (
                  <div role="alert" className="space-y-3">
                    <p className="text-sm text-destructive">
                      Could not load calendar events.{" "}
                      {calendarQuery.error.message}
                    </p>
                    <Button
                      variant="outline"
                      onClick={() => void calendarQuery.refetch()}
                    >
                      Retry
                    </Button>
                  </div>
                ) : (
                  <div className="grid gap-4 xl:grid-cols-[280px_minmax(0,1fr)]">
                    <aside className="space-y-4">
                      <Card>
                        <CardHeader className="pb-2">
                          <CardTitle className="text-base">
                            {calendarMonth.toLocaleDateString(undefined, {
                              month: "long",
                              year: "numeric",
                            })}
                          </CardTitle>
                        </CardHeader>
                        <CardContent>
                          <div className="mb-2 grid grid-cols-7 text-center text-xs text-muted-foreground">
                            {["Su", "Mo", "Tu", "We", "Th", "Fr", "Sa"].map(
                              (day) => (
                                <span key={day} className="py-1">
                                  {day}
                                </span>
                              )
                            )}
                          </div>
                          <div className="grid grid-cols-7 gap-1">
                            {calendarDays.map((day) => {
                              const key = dateKey(day)
                              return (
                                <Button
                                  key={key}
                                  variant={
                                    calendarDate === key ? "default" : "ghost"
                                  }
                                  size="icon"
                                  aria-label={day.toLocaleDateString(
                                    undefined,
                                    { dateStyle: "full" }
                                  )}
                                  aria-pressed={calendarDate === key}
                                  onClick={() => selectCalendarDate(day)}
                                  className={`size-8 p-0 ${day.getMonth() !== calendarMonth.getMonth() ? "text-muted-foreground/50" : ""}`}
                                >
                                  {day.getDate()}
                                </Button>
                              )
                            })}
                          </div>
                        </CardContent>
                      </Card>
                      <Card>
                        <CardHeader className="pb-3">
                          <CardTitle className="text-base">
                            Filter Event Details
                          </CardTitle>
                        </CardHeader>
                        <CardContent className="space-y-3">
                          <Input
                            value={calendarSearch}
                            onChange={(event) =>
                              setCalendarSearch(event.target.value)
                            }
                            placeholder="Search events"
                            aria-label="Search calendar events"
                          />
                          <Select
                            value={calendarStatus}
                            onValueChange={(value) =>
                              setCalendarStatus(value ?? "ALL")
                            }
                          >
                            <SelectTrigger aria-label="Filter calendar by status">
                              <SelectValue />
                            </SelectTrigger>
                            <SelectContent>
                              <SelectItem value="ALL">All statuses</SelectItem>
                              <SelectItem value="OPEN">Open</SelectItem>
                              <SelectItem value="FULL">Full</SelectItem>
                              <SelectItem value="PENDING_APPROVAL">
                                Awaiting approval
                              </SelectItem>
                              <SelectItem value="COMPLETED">
                                Completed
                              </SelectItem>
                              <SelectItem value="CANCELLED">
                                Cancelled
                              </SelectItem>
                              <SelectItem value="REJECTED">Rejected</SelectItem>
                            </SelectContent>
                          </Select>
                        </CardContent>
                      </Card>
                    </aside>
                    <div className="min-w-0">
                      {calendarView === "year" ? (
                        <div className="grid gap-3 sm:grid-cols-2 2xl:grid-cols-3">
                          {Array.from({ length: 12 }, (_, monthIndex) => {
                            const month = new Date(
                              selectedDate.getFullYear(),
                              monthIndex,
                              1
                            )
                            const days = monthGridDays(month)
                            return (
                              <Card key={monthIndex}>
                                <CardHeader className="p-3 pb-1">
                                  <Button
                                    variant="link"
                                    className="h-auto justify-start p-0 font-semibold"
                                    onClick={() => {
                                      selectCalendarDate(month)
                                      setCalendarView("month")
                                    }}
                                  >
                                    {month.toLocaleDateString(undefined, {
                                      month: "long",
                                    })}
                                  </Button>
                                </CardHeader>
                                <CardContent className="p-3 pt-1">
                                  <div className="mb-1 grid grid-cols-7 text-center text-[10px] text-muted-foreground">
                                    {["S", "M", "T", "W", "T", "F", "S"].map(
                                      (weekday, index) => (
                                        <span key={`${weekday}-${index}`}>
                                          {weekday}
                                        </span>
                                      )
                                    )}
                                  </div>
                                  <div className="grid grid-cols-7 gap-px overflow-hidden rounded border border-border bg-border">
                                    {days.map((day) => {
                                      const key = dateKey(day)
                                      const hasEvents =
                                        eventsOnCalendarDate(day).length > 0
                                      return (
                                        <Button
                                          key={key}
                                          variant="ghost"
                                          size="icon"
                                          aria-label={day.toLocaleDateString(
                                            undefined,
                                            { dateStyle: "full" }
                                          )}
                                          onClick={() => {
                                            selectCalendarDate(day)
                                            setCalendarView("day")
                                          }}
                                          className={`relative h-7 w-full rounded-none border-0 bg-background p-0 text-xs hover:bg-muted ${day.getMonth() !== monthIndex ? "text-muted-foreground/50" : ""} ${calendarDate === key ? "bg-muted ring-1 ring-primary ring-inset" : ""}`}
                                        >
                                          {day.getDate()}
                                          {hasEvents && (
                                            <span className="absolute bottom-0.5 size-1 rounded-full bg-primary" />
                                          )}
                                        </Button>
                                      )
                                    })}
                                  </div>
                                </CardContent>
                              </Card>
                            )
                          })}
                        </div>
                      ) : calendarView === "day" ? (
                        <div className="space-y-3">
                          {eventsOnCalendarDate(selectedDate).map((item) => (
                            <Link
                              key={item.id}
                              href={`/dashboard/events/${item.id}`}
                              className="block rounded-lg border bg-card p-4 transition-colors hover:bg-muted/50"
                            >
                              <div className="flex flex-wrap items-center justify-between gap-2">
                                <span className="font-medium">
                                  {item.title}
                                </span>
                                <Badge
                                  variant="outline"
                                  className={eventStatusClass(item.status)}
                                >
                                  {eventStatusLabel(item.status)}
                                </Badge>
                              </div>
                              <p className="mt-2 text-sm text-muted-foreground">
                                {formatDate(item.start_at)} –{" "}
                                {formatDate(item.end_at)}
                                {item.venue_name ? ` · ${item.venue_name}` : ""}
                              </p>
                            </Link>
                          ))}
                          {eventsOnCalendarDate(selectedDate).length === 0 && (
                            <p className="rounded-lg border p-8 text-center text-sm text-muted-foreground">
                              No events are scheduled for this date.
                            </p>
                          )}
                        </div>
                      ) : calendarView === "week" ? (
                        <div>
                          <div className="mb-2 grid grid-cols-7 border-b border-border text-center text-xs text-muted-foreground">
                            {calendarWeekDays.map((day) => (
                              <span key={dateKey(day)} className="py-2">
                                {day.toLocaleDateString(undefined, {
                                  weekday: "short",
                                  day: "numeric",
                                })}
                              </span>
                            ))}
                          </div>
                          <div className="grid grid-cols-7 gap-px overflow-hidden rounded-lg border border-border/70 bg-border/70">
                            {calendarWeekDays.map((day) => {
                              const key = dateKey(day)
                              const dayEvents = eventsOnCalendarDate(day)
                              return (
                                <div
                                  key={key}
                                  className={`min-h-72 min-w-0 space-y-2 bg-background p-2 ${calendarDate === key ? "ring-2 ring-primary ring-inset" : ""}`}
                                >
                                  {dayEvents.map((item) => (
                                    <Link
                                      key={item.id}
                                      href={`/dashboard/events/${item.id}`}
                                      className="block truncate rounded bg-orange-100 px-2 py-1 text-xs text-orange-950 hover:bg-orange-200 dark:bg-orange-950 dark:text-orange-100"
                                      title={item.title}
                                    >
                                      {item.title}
                                    </Link>
                                  ))}
                                  <Button
                                    variant="ghost"
                                    size="sm"
                                    onClick={() => selectCalendarDate(day)}
                                    className="h-7 w-full justify-start p-1 text-xs"
                                  >
                                    View day
                                  </Button>
                                </div>
                              )
                            })}
                          </div>
                        </div>
                      ) : (
                        <>
                          <div className="mb-2 grid grid-cols-7 border-b border-border text-center text-xs text-muted-foreground">
                            {[
                              "Sunday",
                              "Monday",
                              "Tuesday",
                              "Wednesday",
                              "Thursday",
                              "Friday",
                              "Saturday",
                            ].map((day) => (
                              <span key={day} className="py-2">
                                {day.slice(0, 3)}
                              </span>
                            ))}
                          </div>
                          <div className="grid grid-cols-7 gap-px overflow-hidden rounded-lg border border-border bg-border">
                            {calendarDays.map((day) => {
                              const key = dateKey(day)
                              const dayEvents = eventsOnCalendarDate(day)
                              const inMonth =
                                day.getMonth() === calendarMonth.getMonth()
                              return (
                                <Button
                                  key={key}
                                  type="button"
                                  variant="ghost"
                                  size="sm"
                                  aria-pressed={calendarDate === key}
                                  onClick={() => selectCalendarDate(day)}
                                  className={`h-auto min-h-24 w-full min-w-0 flex-col items-start justify-start rounded-none border-0 bg-background p-2 text-left whitespace-normal hover:bg-muted/50 ${!inMonth ? "text-muted-foreground/60" : ""} ${calendarDate === key ? "bg-muted/50 ring-1 ring-primary ring-inset" : ""}`}
                                >
                                  <span
                                    className={`inline-flex size-7 items-center justify-center rounded-full text-sm ${dateKey(new Date()) === key ? "bg-primary text-primary-foreground" : ""}`}
                                  >
                                    {day.getDate()}
                                  </span>
                                  <span className="mt-1 block space-y-1">
                                    {dayEvents.slice(0, 2).map((item) => (
                                      <span
                                        key={item.id}
                                        className="block truncate rounded bg-orange-100 px-1.5 py-0.5 text-[11px] text-orange-950 dark:bg-orange-950 dark:text-orange-100"
                                      >
                                        {item.title}
                                      </span>
                                    ))}
                                    {dayEvents.length > 2 && (
                                      <span className="block text-[11px] text-muted-foreground">
                                        +{dayEvents.length - 2} more
                                      </span>
                                    )}
                                  </span>
                                </Button>
                              )
                            })}
                          </div>
                        </>
                      )}
                    </div>
                  </div>
                )}
              </CardContent>
            </Card>
            {calendarView !== "day" && (
              <section aria-live="polite" className="space-y-3">
                <h3 className="font-semibold">
                  {new Date(`${calendarDate}T00:00:00`).toLocaleDateString(
                    undefined,
                    { dateStyle: "full" }
                  )}
                </h3>
                {calendarQuery.isSuccess && selectedCalendarEvents.length ? (
                  selectedCalendarEvents.map((item) => (
                    <Link
                      key={item.id}
                      href={`/dashboard/events/${item.id}`}
                      className="block rounded-lg border bg-card p-4 transition-colors hover:bg-muted/50"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-medium">{item.title}</span>
                        <Badge
                          variant="outline"
                          className={eventStatusClass(item.status)}
                        >
                          {eventStatusLabel(item.status)}
                        </Badge>
                      </div>
                      <p className="mt-2 text-sm text-muted-foreground">
                        {formatDate(item.start_at)} – {formatDate(item.end_at)}
                        {item.venue_name ? ` · ${item.venue_name}` : ""}
                      </p>
                    </Link>
                  ))
                ) : calendarQuery.isSuccess ? (
                  <p className="rounded-lg border p-6 text-sm text-muted-foreground">
                    No events are scheduled for this date.
                  </p>
                ) : null}
              </section>
            )}
          </section>
        </TabsContent>
      </Tabs>
      <AlertDialog
        open={rejectOpen}
        onOpenChange={(open) => {
          if (!open && !reviewMutation.isPending) setRejectOpen(false)
        }}
      >
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>Reject this event?</AlertDialogTitle>
            <AlertDialogDescription>
              The event will be returned to its organiser with your review
              reason.
            </AlertDialogDescription>
            <div className="space-y-2">
              <Label htmlFor="event-review-comment">Review reason *</Label>
              <Textarea
                id="event-review-comment"
                value={reviewComment}
                maxLength={2000}
                rows={4}
                onChange={(change) => {
                  setReviewComment(change.target.value)
                  setReviewError("")
                }}
              />
            </div>
            {reviewError && (
              <p role="alert" className="text-sm text-destructive">
                {reviewError}
              </p>
            )}
            <div className="flex justify-end gap-2">
              <Button
                variant="outline"
                disabled={reviewMutation.isPending}
                onClick={() => setRejectOpen(false)}
              >
                Keep event
              </Button>
              <Button
                variant="destructive"
                disabled={reviewMutation.isPending}
                onClick={submitRejection}
              >
                {reviewMutation.isPending ? "Saving…" : "Reject event"}
              </Button>
            </div>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
      <AlertDialog
        open={completeOpen}
        onOpenChange={(open) => {
          if (!open && !completeMutation.isPending) setCompleteOpen(false)
        }}
      >
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>Mark this event as completed?</AlertDialogTitle>
            <AlertDialogDescription>
              This will mark the event completed immediately, even if its
              scheduled end time has not passed. New registrations and
              attendance updates will stop, and you can submit the event report.
            </AlertDialogDescription>
            <div className="flex justify-end gap-2">
              <Button
                variant="outline"
                disabled={completeMutation.isPending}
                onClick={() => setCompleteOpen(false)}
              >
                Cancel
              </Button>
              <Button
                disabled={completeMutation.isPending}
                onClick={() => completeMutation.mutate()}
              >
                {completeMutation.isPending ? "Saving…" : "Mark completed"}
              </Button>
            </div>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
    </main>
  )
}
