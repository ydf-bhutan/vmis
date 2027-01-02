"use client"

import Link from "next/link"
import { useRouter } from "next/navigation"
import { useDeferredValue, useEffect, useState, type FormEvent } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { toast } from "sonner"
import { ArrowLeft, CalendarDays, Check, Pencil, X } from "lucide-react"
import { EventShareButton } from "@/features/events/components/event-share-button"
import { eventSharePath } from "@/features/events/lib/event-share"
import { PageTitle } from "@/components/page-title"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import {
  AlertDialog,
  AlertDialogBackdrop,
  AlertDialogDescription,
  AlertDialogPopup,
  AlertDialogPortal,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { UnsavedChangesGuard } from "@/components/unsaved-changes-guard"
import { RefreshButton } from "@/components/list-toolbar"
import { Skeleton } from "@/components/ui/skeleton"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { CoordinatorContributions } from "@/features/service-hours/components/coordinator-contributions"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import {
  useEvent,
  useEventAttendanceQrs,
  useEventFeedback,
  useEventFeedbackSummary,
  useEventReport,
} from "@/features/events/hooks/use-events"
import {
  eventKeys,
  type EventFeedbackFilters,
  getEventAttachmentDownloadUrl,
  getEventChangeRequest,
  getEventReportAttachmentDownloadUrl,
  downloadEventReportDocument,
  deleteEventReportDraft,
  cancelEvent,
  reviewEvent,
  reviewEventChangeRequest,
  saveEventReport,
  reviseEventReport,
  type ReportRevision,
} from "@/features/events/api/events-api"
import {
  uploadEventReportImage,
  validateEventReportImage,
} from "@/features/events/api/event-upload"
import { validateDownloadUrl } from "@/features/management/lib/workflow"
import {
  cleanDescription,
  countWords,
  richTextToPlainText,
} from "@/lib/description"
import {
  EVENT_REPORT_WORD_LIMIT,
  EVENT_RICH_TEXT_MARKUP_LIMIT,
} from "@/features/events/lib/event-rich-text-limits"
import { canReviewEvent } from "@/features/events/lib/event-review"
import { formatEventDate } from "@/features/events/lib/event-time"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import type { EventStatus } from "@/features/events/api/events-api"
import { EventParticipantsPage } from "@/features/events/pages/event-participants-page"
import { EventCertificateRequests } from "@/features/events/components/event-details/event-certificate-requests"
import { EventDetailsOverviewTab } from "@/features/events/components/event-details/event-details-overview-tab"
import { EventReportTab } from "@/features/events/components/event-details/event-report-tab"
import { EventFeedbackTab } from "@/features/events/components/event-details/event-feedback-tab"
type EventDetailsTab =
  "details" | "participants" | "report" | "feedback" | "contributions"
const EVENT_CANCELLATION_REASON_WORD_LIMIT = 400
const EVENT_CANCELLATION_REASON_CHARACTER_LIMIT = 25_000

function label(value: string) {
  return value.charAt(0) + value.slice(1).toLowerCase().replaceAll("_", " ")
}
function eventStatusLabel(status: EventStatus) {
  if (status === "PENDING_APPROVAL") return "Awaiting approval"
  // Finalizing is stored as ARCHIVED: attendance and service hours are locked.
  if (status === "ARCHIVED") return "Finalized"
  return label(status)
}
export function EventDetailsPage({
  eventId,
  initialTab = "details",
}: {
  eventId: string
  initialTab?: EventDetailsTab
}) {
  return (
    <PermissionGate permissions="events.read">
      <EventDetailsContent eventId={eventId} initialTab={initialTab} />
    </PermissionGate>
  )
}

function EventDetailsContent({
  eventId,
  initialTab,
}: {
  eventId: string
  initialTab: EventDetailsTab
}) {
  const access = usePermissions()
  const queryClient = useQueryClient()
  const router = useRouter()
  const activeTab = initialTab
  const [reviewOpen, setReviewOpen] = useState(false)
  const [reviewDecision, setReviewDecision] = useState<"APPROVE" | "REJECT">(
    "REJECT"
  )
  const [reviewComment, setReviewComment] = useState("")
  const [cancelOpen, setCancelOpen] = useState(false)
  const [cancelReason, setCancelReason] = useState("")
  const [cancelError, setCancelError] = useState("")
  const [changeReviewOpen, setChangeReviewOpen] = useState(false)
  const [changeReviewComment, setChangeReviewComment] = useState("")
  const [changeReviewError, setChangeReviewError] = useState("")
  const [reviewError, setReviewError] = useState("")
  const [downloadingAttachmentId, setDownloadingAttachmentId] = useState<
    string | null
  >(null)
  const query = useEvent(eventId)
  const event = query.data
  const [clientNow, setClientNow] = useState<number>()
  useEffect(() => {
    const timer = window.setTimeout(() => setClientNow(Date.now()), 0)
    return () => window.clearTimeout(timer)
  }, [eventId])
  const currentUser = useCurrentUser()
  const canReviewChangeRequests = Boolean(
    event && canReviewEvent(event, currentUser.data?.id, access.can)
  )
  const canViewChangeRequests = Boolean(
    event &&
    (currentUser.data?.id === event.created_by_user_id ||
      event.can_co_manage ||
      access.can(["events.manage_all", "events.approve"]))
  )
  const changeRequestQuery = useQuery({
    queryKey: eventKeys.changeRequest(
      eventId,
      currentUser.data?.id ?? "signed-out"
    ),
    queryFn: ({ signal }) => getEventChangeRequest(eventId, signal),
    enabled: Boolean(canViewChangeRequests && currentUser.data?.id),
  })
  const bannerQuery = useQuery({
    queryKey: [
      ...eventKeys.detail(eventId),
      "banner",
      currentUser.data?.id ?? "signed-out",
      event?.banner_image?.id,
    ],
    queryFn: () =>
      getEventAttachmentDownloadUrl(eventId, event!.banner_image!.id),
    enabled: Boolean(event?.banner_image?.id && currentUser.data?.id),
  })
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
  const [reportAdditionalFields, setReportAdditionalFields] = useState<
    Record<string, string>
  >({})
  const [reportInitiativeStatus, setReportInitiativeStatus] = useState<
    "" | "PLANNED" | "ONGOING" | "COMPLETED"
  >("")
  const [reportBudget, setReportBudget] = useState({
    funds_raised: "",
    funds_received: "",
    expenditure: "",
  })
  const [reportExportPending, setReportExportPending] = useState(false)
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
  const [feedbackFilters, setFeedbackFilters] = useState<EventFeedbackFilters>({
    search: "",
    rating: "ALL",
    hasComment: false,
    sortBy: "newest" as const,
  })
  const deferredFeedbackSearch = useDeferredValue(feedbackFilters.search)
  const feedbackQuery = useEventFeedback(
    eventId,
    currentUser.data?.id,
    feedbackPage,
    { ...feedbackFilters, search: deferredFeedbackSearch },
    Boolean(feedbackAvailable)
  )
  const feedbackSummaryQuery = useEventFeedbackSummary(
    eventId,
    currentUser.data?.id,
    Boolean(feedbackAvailable)
  )
  const attendanceQrs = useEventAttendanceQrs(
    eventId,
    currentUser.data?.id,
    event?.status === "OPEN" ||
      event?.status === "FULL" ||
      event?.status === "COMPLETED"
  )
  const reportSummaryValue =
    reportSummary ?? reportQuery.data?.event_summary ?? ""
  const reportResultsValue =
    reportResults ?? reportQuery.data?.results_challenges ?? ""
  const reportAdditionalFieldValue = (field: string) =>
    reportAdditionalFields[field] ??
    (reportQuery.data?.[field as keyof typeof reportQuery.data] as string) ??
    ""
  const reportBudgetValue = (field: keyof typeof reportBudget) =>
    reportBudget[field] || String(reportQuery.data?.[field] ?? "0")
  const reportInitiativeStatusValue: "" | "PLANNED" | "ONGOING" | "COMPLETED" =
    reportInitiativeStatus ||
    (reportQuery.data?.initiative_status as
      "" | "PLANNED" | "ONGOING" | "COMPLETED" | undefined) ||
    ""
  const canManageReport = Boolean(
    event &&
    access.can("events.update") &&
    (currentUser.data?.id === event.created_by_user_id || event.can_co_manage)
  )
  const canSubmitReport = Boolean(
    canManageReport &&
    (!reportQuery.data ||
      reportQuery.data.status === "DRAFT" ||
      reportQuery.data.status === "RETURNED")
  )
  const canManageEvent =
    currentUser.data?.id === event?.created_by_user_id ||
    event?.can_co_manage ||
    access.can("events.manage_all")
  const canEdit =
    event &&
    access.can("events.update") &&
    canManageEvent &&
    (event.status === "DRAFT" ||
      (event.status === "REJECTED" &&
        currentUser.data?.id === event.created_by_user_id))
  const canEditPublished = Boolean(
    event &&
    access.can("events.update") &&
    canManageEvent &&
    (event.status === "OPEN" || event.status === "FULL") &&
    !event.change_request_pending &&
    event.start_at &&
    clientNow !== undefined &&
    new Date(event.start_at).getTime() > clientNow
  )
  const status = (event?.status ?? "DRAFT") as EventStatus
  const canManageContributions = Boolean(
    event &&
    (event.published_at || event.cancelled_at) &&
    access.can("events.coordinators") &&
    (currentUser.data?.id === event.created_by_user_id ||
      access.can("events.manage_all"))
  )
  const canAssignContributors =
    Boolean(event?.published_at && !event.cancelled_at) &&
    access.can("events.update") &&
    access.can("events.coordinators") &&
    (currentUser.data?.id === event?.created_by_user_id ||
      access.can("events.manage_all")) &&
    ["OPEN", "FULL", "COMPLETED", "ARCHIVED"].includes(status)
  const reviewMutation = useMutation({
    mutationFn: (decision: "APPROVE" | "REJECT") =>
      reviewEvent(eventId, {
        decision,
        comment: reviewComment.trim(),
      }),
    onSuccess: async (_result, decision) => {
      setReviewOpen(false)
      setReviewComment("")
      setReviewError("")
      toast.success(
        decision === "APPROVE"
          ? "Event approved and published."
          : "Event rejected."
      )
      await queryClient.invalidateQueries({ queryKey: eventKeys.all })
      // A person who only approves events sees them only while they wait.
      if (
        queryClient.getQueryState(eventKeys.detail(eventId))?.status === "error"
      )
        router.replace("/dashboard/events")
    },
    onError: (error) =>
      toast.error(
        error instanceof Error
          ? error.message
          : "Could not save the event review."
      ),
  })
  const cancelEventMutation = useMutation({
    mutationFn: () => cancelEvent(eventId, cancelReason.trim()),
    onSuccess: async () => {
      setCancelOpen(false)
      setCancelReason("")
      setCancelError("")
      toast.success("Event cancelled.")
      await queryClient.invalidateQueries({ queryKey: eventKeys.all })
    },
    onError: (error) =>
      setCancelError(
        error instanceof Error ? error.message : "Could not cancel the event."
      ),
  })
  const changeReviewMutation = useMutation({
    mutationFn: (input: {
      requestId: string
      decision: "APPROVE" | "REJECT"
      comment?: string
    }) =>
      reviewEventChangeRequest(eventId, {
        request_id: input.requestId,
        decision: input.decision,
        ...(input.comment ? { comment: input.comment } : {}),
      }),
    onSuccess: async (_result, input) => {
      setChangeReviewOpen(false)
      setChangeReviewComment("")
      setChangeReviewError("")
      toast.success(
        input.decision === "APPROVE"
          ? "Event changes approved. Registered volunteers were notified."
          : "Event changes rejected."
      )
      await queryClient.invalidateQueries({ queryKey: eventKeys.all })
    },
    onError: (error) =>
      toast.error(
        error instanceof Error
          ? error.message
          : "Could not review the event changes."
      ),
  })
  const reportMutation = useMutation({
    mutationFn: async (workflowAction: "SAVE_DRAFT" | "SUBMIT") => {
      const uploadedIds: string[] = []
      for (const file of evidenceFiles)
        uploadedIds.push(await uploadEventReportImage(file))
      return saveEventReport(eventId, {
        event_summary: cleanDescription(reportSummaryValue).html,
        results_challenges: cleanDescription(reportResultsValue).html,
        activity_partners: cleanDescription(
          reportAdditionalFieldValue("activity_partners")
        ).html,
        activity_key_outcomes: cleanDescription(
          reportAdditionalFieldValue("activity_key_outcomes")
        ).html,
        initiative_name: cleanDescription(
          reportAdditionalFieldValue("initiative_name")
        ).html,
        initiative_objective: cleanDescription(
          reportAdditionalFieldValue("initiative_objective")
        ).html,
        initiative_outcome: cleanDescription(
          reportAdditionalFieldValue("initiative_outcome")
        ).html,
        initiative_value_addition: cleanDescription(
          reportAdditionalFieldValue("initiative_value_addition")
        ).html,
        initiative_status: reportInitiativeStatusValue,
        initiative_ydf_alignment: cleanDescription(
          reportAdditionalFieldValue("initiative_ydf_alignment")
        ).html,
        challenges_risks: cleanDescription(
          reportAdditionalFieldValue("challenges_risks")
        ).html,
        opportunities: cleanDescription(
          reportAdditionalFieldValue("opportunities")
        ).html,
        upcoming_plans: cleanDescription(
          reportAdditionalFieldValue("upcoming_plans")
        ).html,
        testimonials: cleanDescription(
          reportAdditionalFieldValue("testimonials")
        ).html,
        media_links: cleanDescription(reportAdditionalFieldValue("media_links"))
          .html,
        funds_raised: Number(reportBudgetValue("funds_raised")) || 0,
        funds_received: Number(reportBudgetValue("funds_received")) || 0,
        expenditure: Number(reportBudgetValue("expenditure")) || 0,
        attachment_file_ids: [
          ...(reportQuery.data?.attachments.map((file) => file.id) ?? []),
          ...uploadedIds,
        ],
        workflow_action: workflowAction,
      })
    },
    onSuccess: async (saved, workflowAction) => {
      void queryClient.invalidateQueries({ queryKey: eventKeys.reportTracker })
      void queryClient.invalidateQueries({ queryKey: ["reports"] })
      void queryClient.invalidateQueries({ queryKey: ["service-hours"] })
      setReportSummary(saved.event_summary)
      setReportResults(saved.results_challenges)
      setReportAdditionalFields({
        activity_partners: saved.activity_partners,
        activity_key_outcomes: saved.activity_key_outcomes,
        initiative_name: saved.initiative_name,
        initiative_objective: saved.initiative_objective,
        initiative_outcome: saved.initiative_outcome,
        initiative_value_addition: saved.initiative_value_addition,
        initiative_ydf_alignment: saved.initiative_ydf_alignment,
        challenges_risks: saved.challenges_risks,
        opportunities: saved.opportunities,
        upcoming_plans: saved.upcoming_plans,
        testimonials: saved.testimonials,
        media_links: saved.media_links,
      })
      setReportInitiativeStatus(saved.initiative_status)
      setReportBudget({
        funds_raised: String(saved.funds_raised),
        funds_received: String(saved.funds_received),
        expenditure: String(saved.expenditure),
      })
      setEvidenceFiles([])
      setReportError("")
      toast.success(
        workflowAction === "SAVE_DRAFT"
          ? "Report draft saved."
          : "Event report submitted."
      )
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
  const reportTextChanged = (value: string | null, saved: unknown) => {
    const current = String(saved ?? "")
    return (
      value !== null &&
      value !== current &&
      cleanDescription(value).html !== cleanDescription(current).html
    )
  }
  const reportUnsaved =
    canSubmitReport &&
    !reportMutation.isPending &&
    !reportQuery.isFetching &&
    (evidenceFiles.length > 0 ||
      reportTextChanged(reportSummary, reportQuery.data?.event_summary) ||
      reportTextChanged(reportResults, reportQuery.data?.results_challenges) ||
      Object.entries(reportAdditionalFields).some(([field, value]) =>
        reportTextChanged(
          value,
          reportQuery.data?.[field as keyof typeof reportQuery.data]
        )
      ) ||
      reportInitiativeStatusValue !==
        (reportQuery.data?.initiative_status ?? "") ||
      (["funds_raised", "funds_received", "expenditure"] as const).some(
        (field) =>
          Number(reportBudgetValue(field)) !==
          Number(reportQuery.data?.[field] ?? 0)
      ))
  function resetReportEditor() {
    setReportSummary(null)
    setReportResults(null)
    setReportAdditionalFields({})
    setReportInitiativeStatus("")
    setReportBudget({
      funds_raised: "",
      funds_received: "",
      expenditure: "",
    })
    setEvidenceFiles([])
    setReportError("")
    setReportSummaryError("")
    setReportResultsError("")
  }
  const revisionMutation = useMutation({
    mutationFn: (input: ReportRevision) => reviseEventReport(eventId, input),
    onSuccess: async (saved) => {
      resetReportEditor()
      queryClient.setQueryData(
        eventKeys.report(eventId, currentUser.data?.id ?? "signed-out"),
        saved
      )
      toast.success("Report returned to draft.")
      void queryClient.invalidateQueries({ queryKey: eventKeys.reportTracker })
      void queryClient.invalidateQueries({ queryKey: ["service-hours"] })
      await queryClient.invalidateQueries({ queryKey: ["reports"] })
    },
    onError: (error) => {
      toast.error(error.message || "Could not update the report.")
      void reportQuery.refetch()
    },
  })
  const reportDeleteMutation = useMutation({
    mutationFn: () => deleteEventReportDraft(eventId),
    onSuccess: async () => {
      setReportSummary("")
      setReportResults("")
      setReportAdditionalFields({})
      setReportInitiativeStatus("")
      setReportBudget({ funds_raised: "", funds_received: "", expenditure: "" })
      setEvidenceFiles([])
      toast.success("Report draft deleted.")
      void queryClient.invalidateQueries({ queryKey: eventKeys.reportTracker })
      await queryClient.invalidateQueries({
        queryKey: eventKeys.report(
          eventId,
          currentUser.data?.id ?? "signed-out"
        ),
      })
    },
    onError: (error) =>
      toast.error(
        error instanceof Error ? error.message : "Could not delete the draft."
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

  async function downloadReportDocument() {
    setReportExportPending(true)
    try {
      const blob = await downloadEventReportDocument(eventId)
      const objectUrl = URL.createObjectURL(blob)
      const link = document.createElement("a")
      link.href = objectUrl
      link.download = `${event?.title || "event"}-report.docx`
      document.body.append(link)
      link.click()
      link.remove()
      window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1000)
    } catch (error) {
      toast.error(
        error instanceof Error
          ? error.message
          : "Could not download the event report."
      )
    } finally {
      setReportExportPending(false)
    }
  }

  function submitReport(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const summaryText = cleanDescription(reportSummaryValue).text
    const resultsText = cleanDescription(reportResultsValue).text
    const summaryError = summaryText ? "" : "Describe the event overview."
    const resultsError = resultsText
      ? ""
      : "Describe at least one key achievement from the event."
    const summaryLengthError =
      countWords(richTextToPlainText(reportSummaryValue)) >
      EVENT_REPORT_WORD_LIMIT
        ? `Overview must be ${EVENT_REPORT_WORD_LIMIT.toLocaleString()} words or fewer.`
        : reportSummaryValue.length > EVENT_RICH_TEXT_MARKUP_LIMIT
          ? "Overview formatting is too long."
          : ""
    const resultsLengthError =
      countWords(richTextToPlainText(reportResultsValue)) >
      EVENT_REPORT_WORD_LIMIT
        ? `Key achievements must be ${EVENT_REPORT_WORD_LIMIT.toLocaleString()} words or fewer.`
        : reportResultsValue.length > EVENT_RICH_TEXT_MARKUP_LIMIT
          ? "Key achievements formatting is too long."
          : ""
    const extraNarrativeFields = [
      "activity_partners",
      "activity_key_outcomes",
      "initiative_name",
      "initiative_objective",
      "initiative_outcome",
      "initiative_value_addition",
      "initiative_ydf_alignment",
      "challenges_risks",
      "opportunities",
      "upcoming_plans",
      "testimonials",
      "media_links",
    ]
    const oversizedField = extraNarrativeFields.find((field) => {
      const value = reportAdditionalFieldValue(field)
      return (
        countWords(richTextToPlainText(value)) > EVENT_REPORT_WORD_LIMIT ||
        value.length > EVENT_RICH_TEXT_MARKUP_LIMIT
      )
    })
    setReportSummaryError(summaryError || summaryLengthError)
    setReportResultsError(resultsError || resultsLengthError)
    setReportError(
      oversizedField
        ? `${oversizedField.replaceAll("_", " ")} must be within the ${EVENT_REPORT_WORD_LIMIT.toLocaleString()} word limit.`
        : ""
    )
    if (
      summaryError ||
      resultsError ||
      summaryLengthError ||
      resultsLengthError ||
      oversizedField
    )
      return
    reportMutation.mutate("SUBMIT")
  }

  function submitReview() {
    const comment = reviewComment.trim()
    if (comment.length < 3) {
      setReviewError(
        reviewDecision === "APPROVE"
          ? "Enter an approval note with at least 3 characters."
          : "Enter a review reason with at least 3 characters."
      )
      return
    }
    reviewMutation.mutate(reviewDecision)
  }

  function submitCancellation() {
    const reason = cancelReason.trim()
    if (reason.length < 3) {
      setCancelError("Enter a cancellation reason of at least 3 characters.")
      return
    }
    if (countWords(reason) > EVENT_CANCELLATION_REASON_WORD_LIMIT) {
      setCancelError(
        `Cancellation reason must be ${EVENT_CANCELLATION_REASON_WORD_LIMIT} words or fewer.`
      )
      return
    }
    cancelEventMutation.mutate()
  }

  function submitChangeRejection() {
    const comment = changeReviewComment.trim()
    if (comment.length < 3) {
      setChangeReviewError("Enter a review reason with at least 3 characters.")
      return
    }
    const request = changeRequestQuery.data
    if (!request) return
    changeReviewMutation.mutate({
      requestId: request.request_id,
      decision: "REJECT",
      comment,
    })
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
        <div className="mt-4 flex flex-wrap gap-2">
          <RefreshButton
            onRefresh={() => void query.refetch()}
            refreshing={query.isFetching}
            refreshLabel="Refresh event details"
          />
          <Button
            variant="outline"
            nativeButton={false}
            render={<Link href="/dashboard/events" />}
          >
            <ArrowLeft className="mr-2 size-4" />
            Back to events
          </Button>
        </div>
      </main>
    )

  const tabsContext = {
    event: event!,
    bannerImageUrl: bannerQuery.data?.download_url,
    status,
    formatDate: (value: string | null) =>
      formatEventDate(value, event!.timezone_name),
    label,
    eventStatusLabel,
    access,
    attendanceQrs,
    downloadingAttachmentId,
    downloadAttachment,
    reviewPending: reviewMutation.isPending,
    onApprove: () => {
      setReviewDecision("APPROVE")
      setReviewComment("")
      setReviewError("")
      setReviewOpen(true)
    },
    onReject: () => {
      setReviewDecision("REJECT")
      setReviewComment("")
      setReviewError("")
      setReviewOpen(true)
    },
    onCancel: () => {
      setCancelReason("")
      setCancelError("")
      setCancelOpen(true)
    },
    reportAvailable: Boolean(reportAvailable),
    reportQuery,
    canSubmitReport,
    resetReportEditor,
    canManageReport,
    reviseReport: revisionMutation.mutate,
    revisionPending: revisionMutation.isPending,
    reportSummaryValue,
    reportResultsValue,
    reportAdditionalFields,
    setReportAdditionalFields,
    reportInitiativeStatus: reportInitiativeStatusValue,
    setReportInitiativeStatus,
    reportBudget: {
      funds_raised: reportBudgetValue("funds_raised"),
      funds_received: reportBudgetValue("funds_received"),
      expenditure: reportBudgetValue("expenditure"),
    },
    setReportBudget,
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
    saveReportDraft: () => reportMutation.mutate("SAVE_DRAFT"),
    deleteReportDraft: () => reportDeleteMutation.mutate(),
    reportDeletePending: reportDeleteMutation.isPending,
    downloadReportAttachment,
    downloadingReportFileId,
    downloadReportDocument,
    reportExportPending,
    feedbackAvailable: Boolean(feedbackAvailable),
    feedbackQuery,
    feedbackSummaryQuery,
    feedbackPage,
    setFeedbackPage,
    feedbackFilters,
    setFeedbackFilters,
  }

  return (
    <main className="mx-auto w-full max-w-[1500px] min-w-0 space-y-5 p-5 sm:p-7 lg:p-8">
      <UnsavedChangesGuard when={reportUnsaved} />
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
        <div className="flex flex-wrap items-center gap-3">
          <RefreshButton
            onRefresh={() => {
              void query.refetch()
              if (changeRequestQuery.isEnabled)
                void changeRequestQuery.refetch()
            }}
            refreshing={query.isFetching || changeRequestQuery.isFetching}
            refreshLabel="Refresh event details"
          />
          {event.published_at && (
            <EventShareButton
              path={eventSharePath(event)}
              title={event.title}
            />
          )}
          {(canEdit || canEditPublished) && (
            <Button
              nativeButton={false}
              render={<Link href={`/dashboard/events/${event.id}/edit`} />}
              className="gap-2"
            >
              <Pencil className="size-4" />
              {event.status === "REJECTED"
                ? "Revise event"
                : canEditPublished
                  ? "Edit event"
                  : "Edit draft"}
            </Button>
          )}
        </div>
      </div>

      {event.change_request_pending && (
        <Alert>
          <AlertTitle>
            {canReviewChangeRequests
              ? "Published event changes need review"
              : "Your event changes are waiting for approval"}
          </AlertTitle>
          <AlertDescription className="space-y-4">
            {changeRequestQuery.data?.fields.map((field) => (
              <div key={field.label} className="space-y-1">
                <p className="font-medium text-foreground">{field.label}</p>
                <p>
                  Current:{" "}
                  <span className="whitespace-pre-wrap">
                    {field.current_value}
                  </span>
                </p>
                <p>
                  Proposed:{" "}
                  <span className="whitespace-pre-wrap">
                    {field.proposed_value}
                  </span>
                </p>
              </div>
            ))}
            {canReviewChangeRequests && changeRequestQuery.data && (
              <div className="flex flex-wrap gap-2">
                <Button
                  type="button"
                  size="sm"
                  disabled={changeReviewMutation.isPending}
                  onClick={() => {
                    const request = changeRequestQuery.data
                    if (request)
                      changeReviewMutation.mutate({
                        requestId: request.request_id,
                        decision: "APPROVE",
                      })
                  }}
                >
                  <Check className="size-4" /> Approve changes
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={changeReviewMutation.isPending}
                  onClick={() => {
                    setChangeReviewComment("")
                    setChangeReviewError("")
                    setChangeReviewOpen(true)
                  }}
                >
                  <X className="size-4" /> Reject changes
                </Button>
              </div>
            )}
          </AlertDescription>
        </Alert>
      )}

      {currentUser.data?.id &&
        canManageEvent &&
        access.can("events.update") &&
        !event.cancelled_at &&
        (status === "COMPLETED" || status === "ARCHIVED") && (
          <EventCertificateRequests
            eventId={eventId}
            userId={currentUser.data.id}
            canReview={access.can("certificates.review_events")}
          />
        )}

      <Tabs
        value={
          activeTab === "contributions" && !canManageContributions
            ? "details"
            : activeTab
        }
        onValueChange={(value) => {
          const nextTab = value as EventDetailsTab
          router.replace(
            nextTab === "details"
              ? `/dashboard/events/${eventId}`
              : `/dashboard/events/${eventId}?tab=${nextTab}`,
            { scroll: false }
          )
        }}
        className="gap-4"
      >
        <TabsList className="gap-1">
          <TabsTrigger value="details">Details</TabsTrigger>
          {access.can("registrations.read") && (
            <TabsTrigger value="participants">Participants</TabsTrigger>
          )}
          {canManageContributions && (
            <TabsTrigger value="contributions">Coordinators</TabsTrigger>
          )}
          <TabsTrigger value="report">Report</TabsTrigger>
          <TabsTrigger value="feedback">Feedback</TabsTrigger>
        </TabsList>
        <EventDetailsOverviewTab context={tabsContext} />
        {access.can("registrations.read") && (
          <TabsContent value="participants">
            <EventParticipantsPage eventId={eventId} embedded />
          </TabsContent>
        )}
        {canManageContributions && (
          <TabsContent value="contributions">
            <CoordinatorContributions
              eventId={eventId}
              canAssign={canAssignContributors}
              canManageCoordinators={access.can([
                "events.manage_all",
                "events.update",
              ])}
              creatorHours={
                event.published_at &&
                !event.cancelled_at &&
                event.creator_earns_hours !== false
                  ? event.service_hours
                  : null
              }
              creatorCredited={event.creator_credit_eligible === true}
              canReview={access.can("hours.verify")}
            />
          </TabsContent>
        )}
        <EventReportTab context={tabsContext} />
        <EventFeedbackTab context={tabsContext} />
      </Tabs>
      <AlertDialog
        open={reviewOpen}
        onOpenChange={(open) => {
          if (!open && !reviewMutation.isPending) setReviewOpen(false)
        }}
      >
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup className="max-w-2xl gap-6 p-6 sm:p-8">
            <div className="space-y-2">
              <AlertDialogTitle>
                {reviewDecision === "APPROVE"
                  ? "Approve this event?"
                  : "Reject this event?"}
              </AlertDialogTitle>
              <AlertDialogDescription>
                {reviewDecision === "APPROVE"
                  ? "The event will be approved and published. Add a short note for the organiser."
                  : "The event will be returned to its organiser with your review reason."}
              </AlertDialogDescription>
            </div>
            <div className="space-y-2">
              <Label htmlFor="event-review-comment">
                {reviewDecision === "APPROVE"
                  ? "Approval note *"
                  : "Review reason *"}
              </Label>
              <Textarea
                id="event-review-comment"
                value={reviewComment}
                maxLength={2000}
                rows={5}
                placeholder={
                  reviewDecision === "APPROVE"
                    ? "Add a short note for the organiser…"
                    : undefined
                }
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
                onClick={() => setReviewOpen(false)}
              >
                Keep event
              </Button>
              <Button
                variant={
                  reviewDecision === "REJECT" ? "destructive" : "default"
                }
                disabled={reviewMutation.isPending}
                onClick={submitReview}
              >
                {reviewMutation.isPending
                  ? "Saving…"
                  : reviewDecision === "APPROVE"
                    ? "Approve event"
                    : "Reject event"}
              </Button>
            </div>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
      <AlertDialog
        open={cancelOpen}
        onOpenChange={(open) => {
          if (!open && !cancelEventMutation.isPending) setCancelOpen(false)
        }}
      >
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>Cancel this event?</AlertDialogTitle>
            <AlertDialogDescription>
              The event “{event?.title}” will be marked cancelled.
            </AlertDialogDescription>
            <div className="space-y-2.5">
              <Label htmlFor="event-cancellation-reason">
                Cancellation reason *
              </Label>
              <Textarea
                id="event-cancellation-reason"
                value={cancelReason}
                maxLength={EVENT_CANCELLATION_REASON_CHARACTER_LIMIT}
                onChange={(change) => {
                  setCancelReason(change.target.value)
                  setCancelError("")
                }}
                placeholder="Briefly explain why this event is being cancelled…"
                aria-invalid={Boolean(cancelError)}
                aria-describedby="event-cancellation-help event-cancellation-count"
                rows={3}
                className="bg-card"
              />
              <div className="flex items-start justify-between gap-4 text-xs text-muted-foreground">
                <p id="event-cancellation-help">
                  Enter at least 3 characters to continue.
                </p>
                <p
                  id="event-cancellation-count"
                  aria-live="polite"
                  className="shrink-0 tabular-nums"
                >
                  {countWords(cancelReason).toLocaleString()} /{" "}
                  {EVENT_CANCELLATION_REASON_WORD_LIMIT.toLocaleString()} words
                </p>
              </div>
            </div>
            {cancelError && (
              <p role="alert" className="text-sm text-destructive">
                {cancelError}
              </p>
            )}
            <div className="flex justify-end gap-2">
              <Button
                type="button"
                variant="outline"
                disabled={cancelEventMutation.isPending}
                onClick={() => setCancelOpen(false)}
              >
                Keep event
              </Button>
              <Button
                type="button"
                variant="destructive"
                disabled={cancelEventMutation.isPending}
                onClick={submitCancellation}
              >
                {cancelEventMutation.isPending ? "Cancelling…" : "Cancel event"}
              </Button>
            </div>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
      <AlertDialog
        open={changeReviewOpen}
        onOpenChange={(open) => {
          if (!open && !changeReviewMutation.isPending)
            setChangeReviewOpen(false)
        }}
      >
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>Reject these event changes?</AlertDialogTitle>
            <AlertDialogDescription>
              The published event will keep its current details. The organizer
              will see your review reason.
            </AlertDialogDescription>
            <div className="space-y-2">
              <Label htmlFor="event-change-review-comment">
                Review reason *
              </Label>
              <Textarea
                id="event-change-review-comment"
                value={changeReviewComment}
                maxLength={2000}
                rows={4}
                onChange={(change) => {
                  setChangeReviewComment(change.target.value)
                  setChangeReviewError("")
                }}
              />
            </div>
            {changeReviewError && (
              <p role="alert" className="text-sm text-destructive">
                {changeReviewError}
              </p>
            )}
            <div className="flex justify-end gap-2">
              <Button
                variant="outline"
                disabled={changeReviewMutation.isPending}
                onClick={() => setChangeReviewOpen(false)}
              >
                Keep event
              </Button>
              <Button
                variant="destructive"
                disabled={changeReviewMutation.isPending}
                onClick={submitChangeRejection}
              >
                {changeReviewMutation.isPending ? "Saving…" : "Reject changes"}
              </Button>
            </div>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
    </main>
  )
}
