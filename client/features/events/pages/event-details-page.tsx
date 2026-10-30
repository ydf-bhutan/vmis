"use client"

import Link from "next/link"
import { useState, type FormEvent } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { toast } from "sonner"
import { ArrowLeft, CalendarDays, Check, Pencil } from "lucide-react"
import { PageTitle } from "@/components/page-title"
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
import { Skeleton } from "@/components/ui/skeleton"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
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
import { cleanDescription, richTextToPlainText } from "@/lib/description"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import type { EventRecord, EventStatus } from "@/features/events/api/events-api"
import { EventParticipantsPage } from "@/features/events/pages/event-participants-page"
import { EventDetailsOverviewTab } from "@/features/events/components/event-details/event-details-overview-tab"
import { EventReportTab } from "@/features/events/components/event-details/event-report-tab"
import { EventFeedbackTab } from "@/features/events/components/event-details/event-feedback-tab"
import { EventCalendarTab } from "@/features/events/components/event-details/event-calendar-tab"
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
      [
        item.title,
        richTextToPlainText(item.venue_name ?? ""),
        item.event_type_name,
      ]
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
    access.can("events.update") &&
    (event.status !== "REJECTED" ||
      currentUser.data?.id === event.created_by_user_id)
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
        event_summary: cleanDescription(reportSummaryValue).html,
        results_challenges: cleanDescription(reportResultsValue).html,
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
    const summaryText = cleanDescription(reportSummaryValue).text
    const resultsText = cleanDescription(reportResultsValue).text
    const summaryError = summaryText
      ? ""
      : "Describe what happened during the event."
    const resultsError = resultsText
      ? ""
      : "Describe the event results and challenges."
    const summaryLengthError =
      summaryText.length > 10000
        ? "Event Summary must be 10,000 characters or fewer."
        : ""
    const resultsLengthError =
      resultsText.length > 10000
        ? "Results & Challenges must be 10,000 characters or fewer."
        : ""
    setReportSummaryError(summaryError || summaryLengthError)
    setReportResultsError(resultsError || resultsLengthError)
    setReportError("")
    if (
      summaryError ||
      resultsError ||
      summaryLengthError ||
      resultsLengthError
    )
      return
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

  const tabsContext = {
    event: event!,
    status,
    formatDate,
    label,
    eventStatusLabel,
    eventStatusClass,
    approvalStatusClass,
    access,
    attendanceQrs,
    downloadingAttachmentId,
    downloadAttachment,
    reviewPending: reviewMutation.isPending,
    onApprove: () => reviewMutation.mutate("APPROVE"),
    onReject: () => {
      setReviewComment("")
      setReviewError("")
      setRejectOpen(true)
    },
    reportAvailable: Boolean(reportAvailable),
    reportQuery,
    canSubmitReport,
    reportSummaryValue,
    reportResultsValue,
    reportSummaryError,
    reportResultsError,
    reportError,
    setReportSummary,
    setReportResults,
    setReportSummaryError,
    setReportResultsError,
    setReportError,
    evidenceFiles,
    setEvidenceFiles,
    reportPending: reportMutation.isPending,
    validateReportImage: validateEventReportImage,
    submitReport,
    downloadReportAttachment,
    downloadingReportFileId,
    feedbackAvailable: Boolean(feedbackAvailable),
    feedbackQuery,
    feedbackPage,
    setFeedbackPage,
    calendarView,
    setCalendarView,
    calendarDate,
    setCalendarDate,
    calendarMonth,
    setCalendarMonth,
    calendarSearch,
    setCalendarSearch,
    calendarStatus,
    setCalendarStatus,
    calendarQuery,
    dateKey,
    monthGridDays,
    calendarDays,
    selectedDate,
    calendarWeekDays,
    selectedCalendarEvents,
    eventsOnCalendarDate,
    navigateCalendar,
    selectCalendarDate,
  }

  return (
    <main className="mx-auto w-full max-w-none space-y-5 p-5 sm:p-7 lg:p-8">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <Button
            variant="outline"
            nativeButton={false}
            render={<Link href="/dashboard/events" />}
            className="mb-4"
          >
            <ArrowLeft className="mr-2 size-4" />
            Back to events
          </Button>
          <PageTitle icon={CalendarDays}>{event.title}</PageTitle>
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
              {event.status === "REJECTED" ? "Revise event" : "Edit draft"}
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
          {access.can("registrations.read") && (
            <TabsTrigger value="participants">Participants</TabsTrigger>
          )}
          <TabsTrigger value="report">Report</TabsTrigger>
          <TabsTrigger value="feedback">Feedback</TabsTrigger>
          <TabsTrigger value="calendar">Calendar</TabsTrigger>
        </TabsList>
        <EventDetailsOverviewTab context={tabsContext} />
        {access.can("registrations.read") && (
          <TabsContent value="participants">
            <EventParticipantsPage eventId={eventId} embedded />
          </TabsContent>
        )}
        <EventReportTab context={tabsContext} />
        <EventFeedbackTab context={tabsContext} />
        <EventCalendarTab context={tabsContext} />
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
