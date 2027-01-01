"use client"

import { StatCards } from "@/components/stat-cards"
import { ToolbarFilter } from "@/components/toolbar-filter"
import { ListToolbar } from "@/components/list-toolbar"
import { SearchField } from "@/components/search-field"
import { StatusBadge } from "@/components/ui/status-badge"

import { useEffect, useState } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import {
  ArrowLeft,
  CheckCircle2,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  EllipsisVertical,
  Download,
  FileSpreadsheet,
  Info,
  ListFilter,
  ListChecks,
  Lock,
  Paperclip,
  Trash2,
  Upload,
  XCircle,
  UsersRound,
} from "lucide-react"
import Link from "next/link"
import { toast } from "sonner"

import { ListEmptyState } from "@/components/empty-state"
import { PageTitle } from "@/components/page-title"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import { Card } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Calendar } from "@/components/ui/calendar"
import { FileUploadPicker } from "@/components/file-upload-picker"
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar"
import { Checkbox } from "@/components/ui/checkbox"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import {
  AlertDialog,
  AlertDialogBackdrop,
  AlertDialogCancel,
  AlertDialogDescription,
  AlertDialogPopup,
  AlertDialogPortal,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import { Skeleton } from "@/components/ui/skeleton"
import {
  Table,
  TableFrame,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import {
  useEvent,
  useEventParticipants,
  invalidateEventParticipation,
  useEventSessionAttendanceAttachments,
  useEventSessionAttendanceSummary,
} from "@/features/events/hooks/use-events"
import {
  eventKeys,
  promoteEventWaitlist,
  bulkUpdateParticipantAttendance,
  exportEventParticipants,
  importEventParticipantAttendance,
  attachEventSessionAttendanceFile,
  removeEventSessionAttendanceFile,
  getEventSessionAttendanceFileDownloadUrl,
} from "@/features/events/api/events-api"
import { uploadAttendanceAttachment } from "@/features/events/api/event-upload"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { userInitials } from "@/features/users/lib/user-identity"
import type { EventScheduleSession } from "@/features/events/api/events-api"

function eventDayLabel(session: EventScheduleSession) {
  const date = new Date(`${session.session_date}T12:00:00Z`).toLocaleDateString(
    "en-US",
    { weekday: "short", month: "short", day: "numeric", timeZone: "UTC" }
  )
  return `Day ${session.session_order + 1} · ${date}`
}

function safeAvatarUrl(value: string | null) {
  if (!value) return undefined
  try {
    const url = new URL(value)
    if (
      !url.username &&
      !url.password &&
      (url.protocol === "https:" ||
        (process.env.NODE_ENV === "development" && url.protocol === "http:"))
    ) {
      return url.toString()
    }
  } catch {
    // Invalid download links fall back to initials.
  }
  return undefined
}

function dateLabel(value: string | null) {
  return value
    ? new Date(value).toLocaleString(undefined, {
        dateStyle: "medium",
        timeStyle: "short",
      })
    : "—"
}

function formatFileSize(bytes: number) {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

const MAX_ATTENDANCE_ATTACHMENT_FILES = 10

function safeDisplayFilename(value: string) {
  return (
    value
      .split(/[\\/]/)
      .pop()
      ?.replace(/[\u0000-\u001f\u007f]/g, "")
      .slice(0, 180) || "Attendance file"
  )
}

function eventDownloadFilename(
  title: string,
  description: string,
  extension: string
) {
  const stem = `${title} - ${description}`
    .normalize("NFKC")
    .replace(/[\u0000-\u001f\u007f<>:"/\\|?*]+/g, "-")
    .replace(/\s+/g, " ")
    .trim()
    .replace(/^[. ]+|[. ]+$/g, "")
    .slice(0, 140)
    .replace(/[. ]+$/g, "")
  return `${stem || "Event attendance"}.${extension}`
}

const STAFF_HINT =
  "Taking part as staff, not counted as a volunteer in programme reports"

export function EventParticipantsPage({
  eventId,
  embedded = false,
}: {
  eventId: string
  embedded?: boolean
}) {
  return (
    <PermissionGate permissions={["events.read", "registrations.read"]}>
      <EventParticipantsContent eventId={eventId} embedded={embedded} />
    </PermissionGate>
  )
}

function EventParticipantsContent({
  eventId,
  embedded,
}: {
  eventId: string
  embedded: boolean
}) {
  const [currentTime, setCurrentTime] = useState<number | null>(null)
  useEffect(() => {
    const updateCurrentTime = () => setCurrentTime(Date.now())
    updateCurrentTime()
    const intervalId = window.setInterval(updateCurrentTime, 30_000)
    return () => window.clearInterval(intervalId)
  }, [])

  const [search, setSearch] = useState("")
  const [attendance, setAttendance] = useState("ALL")
  const [registrationStatus, setRegistrationStatus] = useState("ALL")
  const [sessionId, setSessionId] = useState("ALL")
  const [attendanceView, setAttendanceView] = useState<"ALL" | "DAY">("ALL")
  const [page, setPage] = useState(1)
  const [selectedIds, setSelectedIds] = useState<string[]>([])
  const [importDialogOpen, setImportDialogOpen] = useState(false)
  const [attendanceFilesOpen, setAttendanceFilesOpen] = useState(false)
  const [importFile, setImportFile] = useState<File | null>(null)
  const [attendanceAttachmentFiles, setAttendanceAttachmentFiles] = useState<
    File[]
  >([])
  const [attachmentToRemove, setAttachmentToRemove] = useState<{
    fileId: string
    filename: string
  } | null>(null)
  const [exportingFormat, setExportingFormat] = useState<"csv" | "xlsx" | null>(
    null
  )
  const [bulkActionDialog, setBulkActionDialog] = useState<
    "PRESENT" | "ABSENT" | null
  >(null)
  const eventQuery = useEvent(eventId)
  const sessions = eventQuery.data?.sessions ?? []
  const selectedSessionId =
    sessions.length === 1
      ? sessions[0].id
      : attendanceView === "DAY"
        ? sessions.some((session) => session.id === sessionId)
          ? sessionId
          : (sessions[0]?.id ?? null)
        : null
  const [showWaitlist, setShowWaitlist] = useState(false)
  const rowsQuery = useEventParticipants(
    eventId,
    page,
    search,
    attendance,
    registrationStatus,
    selectedSessionId ?? "ALL",
    !showWaitlist
  )
  const sessionSummaryQuery = useEventSessionAttendanceSummary(
    eventId,
    selectedSessionId
  )
  const attendanceAttachmentsQuery = useEventSessionAttendanceAttachments(
    eventId,
    selectedSessionId,
    attendanceFilesOpen
  )
  const queryClient = useQueryClient()
  const access = usePermissions()
  const currentUser = useCurrentUser()
  const event = eventQuery.data
  // Finalized (stored as ARCHIVED) and cancelled events no longer accept
  // attendance changes; the server rejects them as well.
  const recordsFinalized = event?.status === "ARCHIVED"
  const canRecord =
    access.can("checkins.record") &&
    !recordsFinalized &&
    event?.status !== "CANCELLED" &&
    Boolean(
      event &&
      (event.can_co_manage ||
        currentUser.data?.id === event.created_by_user_id ||
        access.can("events.manage_all"))
    )
  const [queuePage, setQueuePage] = useState(1)
  const queueTail = useEventParticipants(
    eventId,
    queuePage,
    "",
    "ALL",
    "WAITLISTED",
    "ALL",
    showWaitlist && queuePage > 1
  )
  const queueHead = useEventParticipants(
    eventId,
    1,
    "",
    "ALL",
    "WAITLISTED",
    "ALL"
  )
  const queue = queuePage === 1 ? queueHead : queueTail
  const firstId = queueHead.data?.data[0]?.id
  const totalWaiting = queueHead.data?.meta.total_items ?? 0
  const queueMeta = queue.data?.meta
  const [selection, setSelection] = useState<
    Parameters<typeof promoteEventWaitlist>[1] | null
  >(null)
  const [confirmPromotion, setConfirmPromotion] = useState(false)
  const selectedCount =
    selection &&
    selection.first_id === firstId &&
    selection.expected_total === totalWaiting
      ? selection.count
      : 0
  const places =
    event?.capacity == null
      ? totalWaiting
      : Math.max(0, event.capacity - event.registered_count)
  const needsApproval =
    access.can("events.update") &&
    !event?.change_request_pending &&
    event?.approval_status === "APPROVED"
  const increaseBlocked = !access.can("events.update")
    ? "Only event editors can increase capacity."
    : event?.change_request_pending
      ? "Resolve pending event changes before increasing capacity."
      : needsApproval
        ? "A capacity increase needs approval before more volunteers can register."
        : null
  const increase = selectedCount ? selection?.increase_capacity : undefined
  const proposedCapacity = increase
    ? increase.expected_registered + selectedCount
    : null
  const overLimit = proposedCapacity !== null && proposedCapacity > 50000
  const canPromote =
    canRecord &&
    (event?.status === "OPEN" || event?.status === "FULL") &&
    currentTime !== null &&
    Boolean(event.start_at && Date.parse(event.start_at) > currentTime)
  const canSelectWaitlist = canPromote && (places > 0 || !increaseBlocked)
  const promotion = useMutation({
    mutationFn: (input: NonNullable<typeof selection>) =>
      promoteEventWaitlist(eventId, input),
    onSuccess: ({ promoted_count, capacity }, input) => {
      setConfirmPromotion(false)
      setSelection(null)
      setQueuePage(1)
      const message =
        `Registered ${promoted_count} of ${input.count} selected volunteers.` +
        (input.increase_capacity && capacity !== null
          ? ` Event capacity is now ${capacity}.`
          : "")
      if (promoted_count === input.count) toast.success(message)
      else
        toast.info(
          message + " Check available places and the updated waitlist."
        )
    },
    onError: (error: Error) => {
      setConfirmPromotion(false)
      toast.error(error.message || "Could not register volunteers.")
    },
    onSettled: () => invalidateEventParticipation(queryClient, eventId),
  })
  function selectFirst(count: number) {
    setSelection(
      firstId && count
        ? {
            first_id: firstId,
            expected_total: totalWaiting,
            count,
            increase_capacity:
              count > places && event?.capacity != null && !increaseBlocked
                ? {
                    expected_capacity: event.capacity,
                    expected_registered: event.registered_count,
                  }
                : undefined,
          }
        : null
    )
  }
  const promotionDisabled =
    !canPromote ||
    !selectedCount ||
    overLimit ||
    (increase
      ? Boolean(increaseBlocked) ||
        event?.capacity !== increase.expected_capacity ||
        event?.registered_count !== increase.expected_registered
      : !places) ||
    promotion.isPending ||
    queueHead.isError ||
    queue.isError
  const bulkAttendanceMutation = useMutation({
    mutationFn: ({
      registrationIds,
      action,
      sessionId,
    }: {
      registrationIds: string[]
      action: "PRESENT" | "ABSENT"
      sessionId: string | undefined
    }) =>
      bulkUpdateParticipantAttendance(
        eventId,
        registrationIds,
        action,
        sessionId
      ),
    onSuccess: async (result) => {
      setSelectedIds([])
      setBulkActionDialog(null)
      await invalidateEventParticipation(queryClient, eventId)
      toast.success(
        `${result.updated_count} participants marked ${result.action.toLowerCase()}.`
      )
    },
    onError: (error: Error) =>
      toast.error(error.message || "Could not update attendance."),
  })
  const importAttendanceMutation = useMutation({
    mutationFn: async () => {
      if (!importFile) throw new Error("Choose an attendance file")
      return importEventParticipantAttendance(
        eventId,
        selectedSessionId ?? undefined,
        importFile
      )
    },
    onSuccess: async (result) => {
      setImportDialogOpen(false)
      setImportFile(null)
      setSelectedIds([])
      await invalidateEventParticipation(queryClient, eventId)
      toast.success(
        `Updated ${result.updated_count} attendance records: ${result.present_count} present and ${result.absent_count} absent.`
      )
    },
    onError: (error: Error) =>
      toast.error(error.message || "Could not import attendance."),
  })
  const attachAttendanceFileMutation = useMutation({
    mutationFn: async ({
      sessionId,
      files,
    }: {
      sessionId: string
      files: File[]
    }) => {
      let uploadedCount = 0
      const failedFiles: File[] = []
      for (const file of files) {
        try {
          const fileId = await uploadAttendanceAttachment(file)
          await attachEventSessionAttendanceFile(eventId, sessionId, fileId)
          uploadedCount += 1
          setAttendanceAttachmentFiles((current) =>
            current.filter((item) => item !== file)
          )
        } catch {
          failedFiles.push(file)
        }
      }
      return { uploadedCount, failedCount: failedFiles.length }
    },
    onSuccess: async ({ uploadedCount, failedCount }) => {
      if (uploadedCount) {
        await queryClient.invalidateQueries({ queryKey: eventKeys.all })
      }
      if (failedCount) {
        toast.error(
          `${uploadedCount} uploaded; ${failedCount} could not be uploaded. You can retry the remaining files.`
        )
      } else {
        toast.success(
          `${uploadedCount} attendance ${uploadedCount === 1 ? "file" : "files"} added.`
        )
      }
    },
  })
  const removeAttendanceFileMutation = useMutation({
    mutationFn: ({
      sessionId,
      fileId,
    }: {
      sessionId: string
      fileId: string
    }) => removeEventSessionAttendanceFile(eventId, sessionId, fileId),
    onSuccess: async () => {
      setAttachmentToRemove(null)
      await queryClient.invalidateQueries({ queryKey: eventKeys.all })
      toast.success("Attendance file removed from this event day.")
    },
    onError: (error: Error) =>
      toast.error(error.message || "Could not remove the attendance file."),
  })
  const rows = rowsQuery.data?.data ?? []
  const meta = rowsQuery.data?.meta
  const hasActiveFilters = Boolean(
    search.trim() ||
    registrationStatus !== "ALL" ||
    attendance !== "ALL" ||
    (sessions.length > 1 && attendanceView === "DAY")
  )
  const eventStatus = eventQuery.data?.status
  const attendanceActionsOpen = eventStatus === "OPEN" || eventStatus === "FULL"
  const selectedSession = sessions.find(
    (session) => session.id === selectedSessionId
  )
  const selectedSessionIndex = sessions.findIndex(
    (session) => session.id === selectedSessionId
  )
  const selectedSessionDate = selectedSession?.session_date.split("T")[0] ?? ""
  const remainingAttendanceAttachmentSlots = Math.max(
    0,
    MAX_ATTENDANCE_ATTACHMENT_FILES -
      (attendanceAttachmentsQuery.data?.length ?? 0)
  )
  const sessionStarted =
    selectedSession !== undefined &&
    currentTime !== null &&
    new Date(selectedSession.start_at).getTime() <= currentTime
  const sessionEnded =
    selectedSession !== undefined &&
    currentTime !== null &&
    new Date(selectedSession.end_at).getTime() <= currentTime
  const sessionMode = sessions.length > 0
  const allDaysSelected = sessions.length > 1 && attendanceView === "ALL"
  const eventStarted =
    currentTime !== null &&
    Boolean(
      eventQuery.data?.start_at &&
      Date.parse(eventQuery.data.start_at) <= currentTime
    )
  const canBulkMark =
    canRecord &&
    (attendanceActionsOpen || eventStatus === "COMPLETED") &&
    (sessionMode ? sessionStarted : eventStarted)
  const selectableRows = canBulkMark
    ? rows.filter((row) => row.status === "REGISTERED")
    : []
  const selectableIds = new Set(selectableRows.map((row) => row.id))
  const selectedOnPageIds = selectedIds.filter((id) => selectableIds.has(id))
  const selectedOnPage = selectedOnPageIds.length
  const selectionBusy = rowsQuery.isFetching || bulkAttendanceMutation.isPending
  if (
    rowsQuery.isSuccess &&
    !selectionBusy &&
    selectedOnPage !== selectedIds.length
  )
    setSelectedIds(selectedOnPageIds)
  const allSelectableSelected =
    selectableRows.length > 0 && selectedOnPage === selectableRows.length
  const someSelectableSelected = selectedOnPage > 0 && !allSelectableSelected
  const setPageSelection = (checked: boolean) =>
    setSelectedIds(checked ? [...selectableIds] : [])
  const registeredCount = selectedSession
    ? sessionSummaryQuery.data?.registered_count
    : eventQuery.data?.registered_count
  function attendanceCard(value: string) {
    const pressed = attendance === value
    return {
      pressed,
      onPress: () => {
        setAttendance(pressed ? "ALL" : value)
        // Attendance does not apply to withdrawn volunteers.
        if (registrationStatus === "CANCELLED") setRegistrationStatus("ALL")
        setPage(1)
        setSelectedIds([])
      },
    }
  }

  async function downloadRoster(format: "csv" | "xlsx") {
    setExportingFormat(format)
    try {
      const blob = await exportEventParticipants(
        eventId,
        {
          search,
          attendance,
          registrationStatus,
          sessionId: selectedSessionId,
        },
        format
      )
      const objectUrl = URL.createObjectURL(blob)
      const link = document.createElement("a")
      link.href = objectUrl
      const sessionDescription = selectedSession
        ? `Attendance day ${selectedSession.session_order + 1} - ${selectedSession.session_date}`
        : "Attendance roster"
      link.download = eventDownloadFilename(
        eventQuery.data?.title ?? "Event",
        sessionDescription,
        format
      )
      document.body.appendChild(link)
      link.click()
      link.remove()
      window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1000)
      toast.success("Attendance roster downloaded.")
    } catch (error) {
      toast.error(
        error instanceof Error ? error.message : "Could not export attendance."
      )
    } finally {
      setExportingFormat(null)
    }
  }

  async function downloadAttendanceFile(fileId: string) {
    if (!selectedSessionId) return
    try {
      const result = await getEventSessionAttendanceFileDownloadUrl(
        eventId,
        selectedSessionId,
        fileId
      )
      const safeUrl = safeAvatarUrl(result.download_url)
      if (!safeUrl) throw new Error("The file download link is invalid")
      window.location.assign(safeUrl)
    } catch (error) {
      toast.error(
        error instanceof Error
          ? error.message
          : "Could not open attendance file."
      )
    }
  }

  return (
    <section
      className={
        embedded
          ? "w-full min-w-0"
          : "mx-auto w-full max-w-[1500px] min-w-0 p-5 pb-8 sm:p-7 lg:p-8"
      }
    >
      {!embedded && (
        <Button
          variant="outline"
          nativeButton={false}
          render={<Link href="/dashboard/events" />}
          className="mb-4 gap-2"
        >
          <ArrowLeft className="size-4" />
          Back to events
        </Button>
      )}
      {!embedded && (
        <div className="mb-6">
          <PageTitle icon={UsersRound}>Participants</PageTitle>
          {eventQuery.isPending ? (
            <Skeleton className="mt-2 h-5 w-64" />
          ) : (
            <p className="mt-1 text-sm text-muted-foreground">
              {eventQuery.data?.title}
            </p>
          )}
        </div>
      )}

      {embedded && (
        <PageTitle icon={UsersRound} aria-level={2}>
          Event participants
        </PageTitle>
      )}
      <p className="mt-1 text-sm text-muted-foreground">
        Use the roster to review registrations and attendance. The waitlist
        shows volunteers in the order they joined.
      </p>
      <Tabs
        value={showWaitlist ? "waitlist" : "roster"}
        onValueChange={(value) => setShowWaitlist(value === "waitlist")}
        className="mt-7 gap-4"
      >
        <TabsList aria-label="Participant lists">
          <TabsTrigger value="roster">Roster</TabsTrigger>
          <TabsTrigger value="waitlist">
            Waitlist
            {queueHead.isSuccess && totalWaiting > 0 && (
              <Badge variant="secondary">{totalWaiting}</Badge>
            )}
          </TabsTrigger>
        </TabsList>
        <TabsContent value="roster">
          {recordsFinalized ? (
            <Alert className="mb-5">
              <Lock />
              <AlertTitle>Records finalized</AlertTitle>
              <AlertDescription>
                Attendance and service hours for this event are locked and can
                no longer be changed. The event report and certificates are
                still available.
              </AlertDescription>
            </Alert>
          ) : (
            <Alert className="mb-5">
              <Info />
              <AlertTitle>Participant and attendance roster</AlertTitle>
              <AlertDescription>
                Choose a day to view check-in, check-out, and attendance. Bulk
                changes apply to the selected day. Withdrawn volunteers remain
                in the roster; after the event, resolve attendance marked{" "}
                <strong>Needs review</strong>.
              </AlertDescription>
            </Alert>
          )}
          {eventQuery.data && (
            <div className="mb-5">
              <p className="mb-2 text-xs text-muted-foreground">
                {selectedSession
                  ? `Attendance for ${eventDayLabel(selectedSession)}`
                  : "Attendance across the event"}
                {registeredCount !== undefined &&
                  ` · ${registeredCount.toLocaleString()} registered ${registeredCount === 1 ? "volunteer" : "volunteers"}`}
              </p>
              {selectedSession ? (
                <StatCards
                  label="Attendance for the day"
                  pending={sessionSummaryQuery.isPending}
                  cards={[
                    {
                      label: "Needs review",
                      value: sessionSummaryQuery.data?.review_count,
                      ...attendanceCard("REVIEW_REQUIRED"),
                    },
                    {
                      label: "Not marked",
                      value: sessionSummaryQuery.data?.not_marked_count,
                      ...attendanceCard("NOT_MARKED"),
                    },
                    {
                      label: "Present",
                      value: sessionSummaryQuery.data?.present_count,
                      ...attendanceCard("PRESENT"),
                    },
                    {
                      label: "Absent",
                      value: sessionSummaryQuery.data?.absent_count,
                      ...attendanceCard("ABSENT"),
                    },
                  ]}
                />
              ) : (
                // These keep volunteers whose account was deleted and the
                // roster does not, so they do not filter it.
                <StatCards
                  label="Attendance across the event"
                  cards={[
                    {
                      label: "Needing review",
                      value: eventQuery.data.attendance_review_count,
                    },
                    {
                      label: "Attended at least one day",
                      value: eventQuery.data.participated_count,
                    },
                    {
                      label: "Absent all days",
                      value: eventQuery.data.absent_count,
                    },
                    {
                      label: "Withdrawn",
                      value: eventQuery.data.withdrawn_count,
                    },
                  ]}
                />
              )}
            </div>
          )}
          <Card className="mb-4 gap-0 border border-border p-4 shadow-none ring-0">
            {sessions.length > 1 && (
              <div className="mb-4 flex flex-col gap-3 border-b pb-4 sm:flex-row sm:items-center sm:justify-between">
                <Tabs
                  value={attendanceView}
                  onValueChange={(value) => {
                    if (value !== "ALL" && value !== "DAY") return
                    setAttendanceView(value)
                    if (value === "DAY" && sessionId === "ALL")
                      setSessionId(sessions[0]?.id ?? "ALL")
                    setPage(1)
                    setSelectedIds([])
                    setBulkActionDialog(null)
                  }}
                >
                  <TabsList aria-label="Attendance view">
                    <TabsTrigger value="ALL">All days</TabsTrigger>
                    <TabsTrigger value="DAY">Single day</TabsTrigger>
                  </TabsList>
                </Tabs>
                {attendanceView === "DAY" && selectedSession && (
                  <div className="flex flex-wrap items-center gap-2">
                    <Button
                      type="button"
                      variant="outline"
                      size="icon"
                      aria-label="Previous event day"
                      disabled={selectedSessionIndex <= 0}
                      onClick={() => {
                        const previous = sessions[selectedSessionIndex - 1]
                        if (previous) setSessionId(previous.id)
                        setPage(1)
                        setSelectedIds([])
                      }}
                    >
                      <ChevronLeft />
                    </Button>
                    <div className="w-[230px]">
                      <Label className="sr-only" htmlFor="event-attendance-day">
                        Attendance day
                      </Label>
                      <Calendar
                        id="event-attendance-day"
                        value={selectedSessionDate}
                        triggerLabel="Choose event day"
                        helperText="Choose a scheduled event day"
                        disabled={(date) =>
                          !sessions.some(
                            (session) =>
                              session.session_date.split("T")[0] ===
                              `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`
                          )
                        }
                        onValueChange={(date) => {
                          const session = sessions.find(
                            (item) => item.session_date.split("T")[0] === date
                          )
                          if (!session) return
                          setSessionId(session.id)
                          setPage(1)
                          setSelectedIds([])
                          setBulkActionDialog(null)
                        }}
                      />
                    </div>
                    <Button
                      type="button"
                      variant="outline"
                      size="icon"
                      aria-label="Next event day"
                      disabled={selectedSessionIndex >= sessions.length - 1}
                      onClick={() => {
                        const next = sessions[selectedSessionIndex + 1]
                        if (next) setSessionId(next.id)
                        setPage(1)
                        setSelectedIds([])
                      }}
                    >
                      <ChevronRight />
                    </Button>
                  </div>
                )}
              </div>
            )}
            <div className="flex items-center gap-2 text-sm font-medium">
              <ListFilter className="size-4 text-muted-foreground" />
              Find participants
            </div>
            <div className="mt-4 space-y-4">
              <ListToolbar
                onRefresh={() => {
                  void rowsQuery.refetch()
                  void eventQuery.refetch()
                  if (selectedSessionId) void sessionSummaryQuery.refetch()
                }}
                refreshing={
                  rowsQuery.isFetching ||
                  eventQuery.isFetching ||
                  sessionSummaryQuery.isFetching
                }
                secondaryActions={
                  <>
                    {selectableRows.length > 0 && (
                      <DropdownMenu>
                        <DropdownMenuTrigger
                          render={
                            <Button
                              type="button"
                              variant="outline"
                              className="shrink-0"
                              disabled={selectedOnPage === 0 || selectionBusy}
                            />
                          }
                        >
                          <ListChecks className="size-4" />
                          Bulk actions
                          {selectedOnPage ? ` (${selectedOnPage})` : ""}
                          <ChevronDown className="size-4" />
                        </DropdownMenuTrigger>
                        <DropdownMenuContent align="end" className="min-w-56">
                          <DropdownMenuItem
                            onClick={() => setBulkActionDialog("PRESENT")}
                          >
                            <CheckCircle2 />
                            Mark selected present
                          </DropdownMenuItem>
                          <DropdownMenuItem
                            disabled={
                              sessionMode
                                ? !sessionEnded
                                : eventStatus !== "COMPLETED"
                            }
                            onClick={() => setBulkActionDialog("ABSENT")}
                          >
                            <XCircle />
                            Mark selected absent
                          </DropdownMenuItem>
                        </DropdownMenuContent>
                      </DropdownMenu>
                    )}
                    {canRecord && (
                      <>
                        <Button
                          type="button"
                          variant="outline"

                          disabled={
                            !canBulkMark || importAttendanceMutation.isPending
                          }
                          onClick={() => setImportDialogOpen(true)}
                        >
                          <Upload className="size-4" />
                          Import attendance
                        </Button>
                      </>
                    )}
                    <Button
                      type="button"
                      variant="outline"

                      disabled={!selectedSession}
                      onClick={() => setAttendanceFilesOpen(true)}
                    >
                      <Paperclip className="size-4" />
                      Attendance files
                    </Button>
                  </>
                }
                actions={
                  <DropdownMenu>
                    <DropdownMenuTrigger
                      render={
                        <Button
                          type="button"
                          variant="outline"

                          disabled={exportingFormat !== null}
                        />
                      }
                    >
                      <Download className="size-4" />
                      {exportingFormat ? "Preparing export…" : "Export"}
                      <ChevronDown className="size-4" />
                    </DropdownMenuTrigger>
                    <DropdownMenuContent align="end" className="min-w-48">
                      <DropdownMenuItem
                        onClick={() => void downloadRoster("xlsx")}
                      >
                        <FileSpreadsheet />
                        Excel workbook (.xlsx)
                      </DropdownMenuItem>
                      <DropdownMenuItem
                        onClick={() => void downloadRoster("csv")}
                      >
                        <Download />
                        CSV file (.csv)
                      </DropdownMenuItem>
                    </DropdownMenuContent>
                  </DropdownMenu>
                }
                primaryControl={
                  <SearchField
                    label="Search by name or email"
                    id="event-participant-search"
                    value={search}
                    onChange={(next) => {
                      setSearch(next)
                      setPage(1)
                      setSelectedIds([])
                    }}
                  />
                }
              >
                <ToolbarFilter
                  label="Registration"
                  options={[
                    { value: "ALL", label: "All registrations" },
                    { value: "REGISTERED", label: "Registered" },
                    { value: "CANCELLED", label: "Withdrawn" },
                  ]}
                  value={registrationStatus}
                  onChange={(value) => {
                    setRegistrationStatus(value ?? "ALL")
                    if (value === "CANCELLED") {
                      setAttendance("ALL")
                      setSessionId("ALL")
                    }
                    setPage(1)
                    setSelectedIds([])
                    setBulkActionDialog(null)
                  }}
                />
                <ToolbarFilter
                  label="Attendance"
                  options={[
                    { value: "ALL", label: "All attendance" },
                    { value: "PRESENT", label: "Present" },
                    { value: "ABSENT", label: "Absent" },
                    { value: "REVIEW_REQUIRED", label: "Needs review" },
                    { value: "NOT_MARKED", label: "Not marked" },
                  ]}
                  value={attendance}
                  disabled={registrationStatus === "CANCELLED"}
                  onChange={(value) => {
                    setAttendance(value ?? "ALL")
                    setPage(1)
                    setSelectedIds([])
                  }}
                />
                {hasActiveFilters && (
                  <Button
                    type="button"

                    variant="ghost"
                    onClick={() => {
                      setSearch("")
                      setRegistrationStatus("REGISTERED")
                      setAttendance("ALL")
                      setSessionId("ALL")
                      setAttendanceView("ALL")
                      setPage(1)
                      setSelectedIds([])
                      setBulkActionDialog(null)
                    }}
                  >
                    Clear filters
                  </Button>
                )}
              </ListToolbar>
            </div>
            {canRecord && selectedOnPage === 0 && (
              <p className="mt-2 text-xs text-muted-foreground">
                {allDaysSelected
                  ? "Choose Single day to import attendance, manage attendance files, or select volunteers for bulk attendance."
                  : selectedSession && !sessionStarted
                    ? "Bulk attendance is available when this event day starts."
                    : selectableRows.length
                      ? "Select volunteers in the table to enable bulk attendance."
                      : "Bulk attendance requires eligible registered volunteers."}
              </p>
            )}
            {sessionMode && selectedSession && !sessionEnded && canBulkMark && (
              <p className="mt-2 text-xs text-muted-foreground">
                Volunteers can be marked absent after this event day ends.
              </p>
            )}
          </Card>
          {rowsQuery.isError ? (
            <div role="alert" className="rounded-xl border bg-card p-5">
              <p>{rowsQuery.error.message || "Could not load participants."}</p>
              <Button
                className="mt-3"
                variant="outline"
                onClick={() => void rowsQuery.refetch()}
              >
                Retry
              </Button>
            </div>
          ) : rowsQuery.isPending ? (
            <div className="space-y-3 rounded-lg border bg-card p-5">
              {Array.from({ length: 6 }, (_, index) => (
                <Skeleton key={index} className="h-10 w-full" />
              ))}
            </div>
          ) : rows.length === 0 ? (
            <ListEmptyState
              icon={UsersRound}
              title={
                hasActiveFilters || page > 1
                  ? "No matching participants"
                  : "No participants yet"
              }
              description={
                hasActiveFilters || page > 1
                  ? "Try changing or clearing your filters to see more participants."
                  : "Volunteers appear here after they register for this event."
              }
              filtered={Boolean(
                search.trim() ||
                registrationStatus !== "ALL" ||
                attendance !== "ALL" ||
                (sessions.length > 1 && sessionId !== "ALL") ||
                page > 1
              )}
              onReset={() => {
                setSearch("")
                setRegistrationStatus("ALL")
                setAttendance("ALL")
                setSessionId("ALL")
                setAttendanceView("ALL")
                setPage(1)
                setSelectedIds([])
              }}
            />
          ) : (
            <>
              <TableFrame>
                <Table
                  responsive
                  className="w-full min-w-[900px] table-fixed xl:min-w-0"
                >
                  <TableHeader>
                    <TableRow className="bg-muted/50">
                      {selectableRows.length > 0 && (
                        <TableHead
                          mobileControl="selection"
                          className="w-12 pl-4"
                        >
                          <Checkbox
                            aria-label="Select all eligible participants on this page"
                            checked={allSelectableSelected}
                            indeterminate={someSelectableSelected}
                            disabled={selectionBusy}
                            onCheckedChange={setPageSelection}
                          />
                        </TableHead>
                      )}
                      <TableHead
                        className={allDaysSelected ? "w-[35%]" : "w-[28%]"}
                      >
                        Volunteer
                      </TableHead>
                      {allDaysSelected ? (
                        <>
                          <TableHead className="w-[35%]">
                            Attendance across days
                          </TableHead>
                          <TableHead className="w-[20%]">
                            Hours credited
                          </TableHead>
                        </>
                      ) : (
                        <>
                          <TableHead className="w-[20%]">
                            {selectedSession
                              ? `Attendance · ${eventDayLabel(selectedSession)}`
                              : "Attendance status"}
                          </TableHead>
                          <TableHead className="w-[16%]">Checked in</TableHead>
                          <TableHead className="w-[16%]">Checked out</TableHead>
                          <TableHead className="w-[14%]">
                            Hours credited
                          </TableHead>
                        </>
                      )}
                      <TableHead className="w-[6%] text-right">
                        Actions
                      </TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {rows.map((row) => (
                      <TableRow key={row.id} className="align-middle">
                        {selectableRows.length > 0 && (
                          <TableCell mobile="selection" className="pl-4">
                            <Checkbox
                              aria-label={
                                selectableIds.has(row.id)
                                  ? `Select ${row.volunteer_name}`
                                  : `${row.volunteer_name} is unavailable for bulk attendance`
                              }
                              checked={
                                selectableIds.has(row.id) &&
                                selectedIds.includes(row.id)
                              }
                              disabled={
                                selectionBusy || !selectableIds.has(row.id)
                              }
                              onCheckedChange={(checked) =>
                                setSelectedIds((current) =>
                                  checked
                                    ? Array.from(new Set([...current, row.id]))
                                    : current.filter((id) => id !== row.id)
                                )
                              }
                            />
                          </TableCell>
                        )}
                        <TableCell mobile="title" className="py-3">
                          <div className="flex min-w-0 items-center gap-3">
                            <Avatar className="size-10">
                              {safeAvatarUrl(row.avatar_url) && (
                                <AvatarImage
                                  src={safeAvatarUrl(row.avatar_url)}
                                  alt={`${row.volunteer_name} avatar`}
                                  className="object-cover"
                                  referrerPolicy="no-referrer"
                                />
                              )}
                              <AvatarFallback>
                                {userInitials(row.volunteer_name)}
                              </AvatarFallback>
                            </Avatar>
                            <div className="min-w-0">
                              <p className="flex min-w-0 items-center gap-2">
                                <span
                                  className="truncate font-medium"
                                  title={row.volunteer_name}
                                >
                                  {row.volunteer_name}
                                </span>
                                {row.participation_basis === "STAFF" && (
                                  <Badge variant="outline" title={STAFF_HINT}>
                                    Staff
                                  </Badge>
                                )}
                              </p>
                              <p
                                className="truncate text-xs text-muted-foreground"
                                title={row.email}
                              >
                                {row.email}
                              </p>
                              {row.phone && (
                                <p className="text-xs text-muted-foreground">
                                  {row.phone}
                                </p>
                              )}
                            </div>
                          </div>
                        </TableCell>
                        {allDaysSelected ? (
                          <>
                            <TableCell
                              mobile="wide"
                              mobileLabel="Attendance across days"
                              className="py-3"
                            >
                              {row.status === "CANCELLED" ? (
                                <StatusBadge>Withdrawn</StatusBadge>
                              ) : (
                                (() => {
                                  const attendanceByDay = sessions.map(
                                    (session) =>
                                      row.session_attendance.find(
                                        (item) => item.session_id === session.id
                                      )
                                  )
                                  const present = attendanceByDay.filter(
                                    (item) =>
                                      item?.attendance_status === "PRESENT" &&
                                      !item.attendance_review_required
                                  ).length
                                  const absent = attendanceByDay.filter(
                                    (item) =>
                                      item?.attendance_status === "ABSENT" &&
                                      !item.attendance_review_required
                                  ).length
                                  const review = attendanceByDay.filter(
                                    (item) => item?.attendance_review_required
                                  ).length
                                  const notMarked = Math.max(
                                    0,
                                    sessions.length - present - absent - review
                                  )
                                  return (
                                    <div className="space-y-1">
                                      <p className="text-sm font-medium">
                                        {present} of {sessions.length} days
                                        present
                                      </p>
                                      <p className="text-xs text-muted-foreground">
                                        Present {present} · Absent {absent} ·
                                        Needs review {review} · Not marked{" "}
                                        {notMarked}
                                      </p>
                                    </div>
                                  )
                                })()
                              )}
                            </TableCell>
                            <TableCell
                              mobileLabel="Hours credited"
                              className="py-3"
                            >
                              {row.status === "CANCELLED"
                                ? "—"
                                : (() => {
                                    const hours = row.session_attendance
                                      .filter(
                                        (item) =>
                                          item.attendance_status ===
                                            "PRESENT" &&
                                          !item.attendance_review_required
                                      )
                                      .reduce(
                                        (total, item) =>
                                          total + Number(item.service_hours),
                                        0
                                      )
                                    return hours > 0
                                      ? `${hours.toFixed(2)} hours`
                                      : "—"
                                  })()}
                            </TableCell>
                          </>
                        ) : (
                          <>
                            <TableCell
                              mobile="wide"
                              mobileLabel="Attendance status"
                              className="py-3"
                            >
                              {(() => {
                                const dayAttendance = selectedSession
                                  ? row.session_attendance.find(
                                      (item) =>
                                        item.session_id === selectedSession.id
                                    )
                                  : null
                                const status = selectedSession
                                  ? dayAttendance?.attendance_review_required
                                    ? "Needs review"
                                    : dayAttendance?.attendance_status ===
                                        "PRESENT"
                                      ? "Present"
                                      : dayAttendance?.attendance_status ===
                                          "ABSENT"
                                        ? "Absent"
                                        : "Not marked"
                                  : row.attendance_review_required
                                    ? "Needs review"
                                    : row.attendance_status === "NOT_MARKED"
                                      ? "Not marked"
                                      : row.attendance_status === "PRESENT"
                                        ? "Present"
                                        : "Absent"
                                return (
                                  <StatusBadge>
                                    {row.status === "CANCELLED"
                                      ? "Withdrawn"
                                      : status}
                                  </StatusBadge>
                                )
                              })()}
                            </TableCell>
                            <TableCell
                              mobileLabel="Checked in"
                              className="py-3 text-sm"
                            >
                              {dateLabel(
                                selectedSession
                                  ? (row.session_attendance.find(
                                      (item) =>
                                        item.session_id === selectedSession.id
                                    )?.check_in_at ?? null)
                                  : row.check_in_at
                              )}
                            </TableCell>
                            <TableCell
                              mobileLabel="Checked out"
                              className="py-3 text-sm"
                            >
                              {dateLabel(
                                selectedSession
                                  ? (row.session_attendance.find(
                                      (item) =>
                                        item.session_id === selectedSession.id
                                    )?.check_out_at ?? null)
                                  : row.check_out_at
                              )}
                            </TableCell>
                            <TableCell
                              mobileLabel="Hours credited"
                              className="py-3"
                            >
                              {selectedSession
                                ? (() => {
                                    const dayAttendance =
                                      row.session_attendance.find(
                                        (item) =>
                                          item.session_id === selectedSession.id
                                      )
                                    return dayAttendance?.attendance_review_required
                                      ? "Pending"
                                      : dayAttendance?.attendance_status ===
                                          "PRESENT"
                                        ? `${Number(selectedSession.service_hours).toFixed(2)} hours`
                                        : "—"
                                  })()
                                : row.attendance_status === "PRESENT" &&
                                    !row.attendance_review_required &&
                                    eventQuery.data?.service_hours != null
                                  ? `${Number(eventQuery.data?.service_hours).toFixed(2)} hours`
                                  : "—"}
                            </TableCell>
                          </>
                        )}
                        <TableCell mobile="action" className="py-3 text-right">
                          <DropdownMenu>
                            <DropdownMenuTrigger
                              render={
                                <Button
                                  type="button"
                                  variant="ghost"
                                  size="icon"
                                  aria-label={`Actions for ${row.volunteer_name}`}
                                />
                              }
                            >
                              <EllipsisVertical className="size-4" />
                            </DropdownMenuTrigger>
                            <DropdownMenuContent
                              align="end"
                              className="min-w-56"
                            >
                              <DropdownMenuItem
                                render={
                                  <Link
                                    href={`/dashboard/events/${eventId}/participants/${row.id}`}
                                  />
                                }
                              >
                                {selectedSession
                                  ? row.session_attendance.some(
                                      (item) =>
                                        item.session_id ===
                                          selectedSession.id &&
                                        item.attendance_review_required
                                    )
                                    ? "Review attendance"
                                    : "View participant details"
                                  : row.attendance_review_required
                                    ? "Review attendance"
                                    : "View participant details"}
                              </DropdownMenuItem>
                            </DropdownMenuContent>
                          </DropdownMenu>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>

                {meta && (
                  <DataTablePagination
                    page={page}
                    pageSize={meta.page_size}
                    totalItems={meta.total_items}
                    onPageChange={(nextPage) => {
                      setSelectedIds([])
                      setPage(nextPage)
                    }}
                  />
                )}
              </TableFrame>
            </>
          )}
        </TabsContent>
        <TabsContent value="waitlist" className="space-y-3">
          <Alert>
            <Info />
            <AlertTitle>
              {event?.status === "FULL" ? "Event full" : "Waitlist order"}
            </AlertTitle>
            <AlertDescription>
              Volunteers are listed in join order. If someone withdraws before
              the event starts, the next eligible volunteer is registered
              automatically.
            </AlertDescription>
          </Alert>
          {queue.isError || queueHead.isError ? (
            <Button
              variant="outline"
              onClick={() => {
                void queueHead.refetch()
                if (queuePage !== 1) void queue.refetch()
              }}
            >
              Retry loading waitlist
            </Button>
          ) : queue.isPending || queueHead.isPending ? (
            <Skeleton className="h-12 w-full" />
          ) : !queue.data.data.length ? (
            <ListEmptyState
              icon={UsersRound}
              title="No volunteers waiting"
              description="Volunteers will appear here when they join the waitlist."
              filtered={queuePage > 1}
              onReset={() => setQueuePage(1)}
            />
          ) : (
            <>
              {canPromote &&
                increaseBlocked &&
                (places === 0 || selectedCount > places) && (
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="text-sm text-muted-foreground">
                      {increaseBlocked}
                    </p>
                    {needsApproval && (
                      <Button
                        nativeButton={false}
                        variant="outline"
                        render={
                          <Link
                            href={`/dashboard/events/${encodeURIComponent(eventId)}/edit`}
                          />
                        }
                      >
                        Edit event
                      </Button>
                    )}
                  </div>
                )}
              {canSelectWaitlist && (
                <>
                  <ListToolbar
                    className="max-sm:[&_[data-slot=list-toolbar-actions]]:w-full"
                    primaryControl={
                      <div className="flex items-center gap-2">
                        <Label htmlFor="waitlist-count" className="shrink-0">
                          Select first
                        </Label>
                        <Input
                          id="waitlist-count"
                          className="w-20 tabular-nums"
                          type="number"
                          min={1}
                          max={totalWaiting}
                          placeholder="0"
                          value={selectedCount || ""}
                          disabled={promotion.isPending}
                          onChange={(e) =>
                            selectFirst(
                              Math.min(
                                totalWaiting,
                                Math.max(
                                  0,
                                  Math.floor(e.target.valueAsNumber || 0)
                                )
                              )
                            )
                          }
                        />
                      </div>
                    }
                    actions={
                      <Button
                        className="h-auto min-h-8 whitespace-normal max-sm:w-full"
                        disabled={promotionDisabled}
                        onClick={() => setConfirmPromotion(true)}
                      >
                        {increase
                          ? "Increase capacity and register"
                          : "Register selected"}
                        {selectedCount ? ` (${selectedCount})` : ""}
                      </Button>
                    }
                  />
                  <p role="status" className="text-sm text-muted-foreground">
                    {event?.capacity == null
                      ? "No capacity limit."
                      : `${places} open ${places === 1 ? "place" : "places"}.`}
                    {overLimit
                      ? " Select fewer volunteers. Capacity cannot exceed 50,000."
                      : selectedCount > places &&
                        (increase
                          ? ` Capacity will increase from ${increase.expected_capacity} to ${proposedCapacity} if all selected volunteers qualify.`
                          : " Remaining eligible volunteers will keep their order.")}
                  </p>
                </>
              )}
              <TableFrame>
                <Table>
                  <TableHeader>
                    <TableRow>
                      {canSelectWaitlist && (
                        <TableHead
                          mobileControl="selection"
                          className="w-12 pl-4"
                        >
                          <Checkbox
                            aria-label="Select all waitlisted volunteers"
                            checked={selectedCount === totalWaiting}
                            indeterminate={
                              selectedCount > 0 && selectedCount < totalWaiting
                            }
                            disabled={promotion.isPending}
                            onCheckedChange={(checked) =>
                              selectFirst(checked ? totalWaiting : 0)
                            }
                          />
                        </TableHead>
                      )}
                      <TableHead className="w-24">Position</TableHead>
                      <TableHead>Volunteer</TableHead>
                      <TableHead className="w-1/3">Joined waitlist</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {queue.data.data.map((row, index) => {
                      const position =
                        (queue.data.meta.page - 1) * queue.data.meta.page_size +
                        index +
                        1
                      return (
                        <TableRow
                          key={row.id}
                          data-state={
                            canSelectWaitlist && position <= selectedCount
                              ? "selected"
                              : undefined
                          }
                        >
                          {canSelectWaitlist && (
                            <TableCell className="w-12 pl-4">
                              <Checkbox
                                aria-label={
                                  position <= selectedCount
                                    ? `Deselect position ${position} and everyone after`
                                    : `Select first ${position} volunteers`
                                }
                                checked={position <= selectedCount}
                                disabled={promotion.isPending}
                                onCheckedChange={(checked) =>
                                  selectFirst(checked ? position : position - 1)
                                }
                              />
                            </TableCell>
                          )}
                          <TableCell className="tabular-nums">
                            {position}
                          </TableCell>
                          <TableCell
                            mobile="title"
                            className="py-3 whitespace-normal"
                          >
                            <div className="flex min-w-0 items-center gap-3">
                              <Avatar className="size-10">
                                {safeAvatarUrl(row.avatar_url) && (
                                  <AvatarImage
                                    src={safeAvatarUrl(row.avatar_url)}
                                    alt={`${row.volunteer_name} avatar`}
                                    className="object-cover"
                                    referrerPolicy="no-referrer"
                                  />
                                )}
                                <AvatarFallback>
                                  {userInitials(row.volunteer_name)}
                                </AvatarFallback>
                              </Avatar>
                              <div className="min-w-0 [overflow-wrap:anywhere]">
                                <p className="font-medium">
                                  {row.volunteer_name}
                                </p>
                                {row.email &&
                                  row.email !== row.volunteer_name && (
                                    <p className="text-xs text-muted-foreground">
                                      {row.email}
                                    </p>
                                  )}
                              </div>
                            </div>
                          </TableCell>
                          <TableCell className="whitespace-normal">
                            {dateLabel(row.waitlisted_at ?? null)}
                          </TableCell>
                        </TableRow>
                      )
                    })}
                  </TableBody>
                </Table>
                {queueMeta && (
                  <DataTablePagination
                    page={queuePage}
                    pageSize={queueMeta.page_size}
                    totalItems={queueMeta.total_items}
                    onPageChange={setQueuePage}
                  />
                )}
              </TableFrame>
            </>
          )}
        </TabsContent>
      </Tabs>
      <Dialog
        open={confirmPromotion}
        onOpenChange={(open) => {
          if (!promotion.isPending) setConfirmPromotion(open)
        }}
      >
        <DialogContent className="sm:max-w-xl">
          <DialogHeader>
            <DialogTitle>
              {increase
                ? "Increase capacity and register volunteers?"
                : "Register volunteers from the waitlist?"}
            </DialogTitle>
            <DialogDescription>
              {promotionDisabled && !promotion.isPending
                ? "The waitlist or available places changed. Review the queue again."
                : increase
                  ? `Event capacity will increase from ${increase.expected_capacity} to ${proposedCapacity} if everyone qualifies. The first ${selectedCount === 1 ? "volunteer" : selectedCount + " volunteers"} on the waitlist will be registered and notified. Anyone who is ineligible or has a schedule conflict will be removed without adding a place.`
                  : `Up to ${Math.min(places, selectedCount)} of the first ${selectedCount} will be registered in order and notified. Volunteers who are ineligible or have a schedule conflict will be removed from the queue.`}
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button
              variant="outline"
              disabled={promotion.isPending}
              onClick={() => setConfirmPromotion(false)}
            >
              Cancel
            </Button>
            <Button
              disabled={promotionDisabled}
              onClick={() => {
                if (selection) promotion.mutate(selection)
              }}
            >
              {promotion.isPending
                ? "Registering…"
                : increase
                  ? "Increase capacity and register"
                  : "Confirm registration"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
      <Dialog
        open={importDialogOpen}
        onOpenChange={(open) => {
          if (!importAttendanceMutation.isPending) {
            setImportDialogOpen(open)
            if (!open) setImportFile(null)
          }
        }}
      >
        <DialogContent className="sm:max-w-xl">
          <DialogHeader>
            <DialogTitle>Import attendance</DialogTitle>
            <DialogDescription>
              {selectedSession
                ? `Update attendance for ${eventDayLabel(selectedSession)}. Use a CSV or Excel workbook exported for this same event day.`
                : "Use a CSV or Excel workbook exported for this event."}
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-3">
            <Label htmlFor="attendance-import-file">Attendance file</Label>
            <Input
              id="attendance-import-file"
              type="file"
              accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
              disabled={importAttendanceMutation.isPending}
              onChange={(event) => {
                const file = event.target.files?.[0] ?? null
                if (file && file.size > 5 * 1024 * 1024) {
                  toast.error("Choose a file no larger than 5 MB.")
                  event.target.value = ""
                  setImportFile(null)
                  return
                }
                setImportFile(file)
              }}
            />
            <p className="text-sm text-muted-foreground">
              Keep the Registration ID column unchanged. Set Attendance status
              to Present or Absent. Only registered volunteers in this event can
              be updated; all rows are checked before any changes are saved.
            </p>
            {importFile && (
              <p className="text-sm" aria-live="polite">
                Selected: {importFile.name}
              </p>
            )}
          </div>
          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              disabled={importAttendanceMutation.isPending}
              onClick={() => setImportDialogOpen(false)}
            >
              Cancel
            </Button>
            <Button
              type="button"
              disabled={!importFile || importAttendanceMutation.isPending}
              onClick={() => importAttendanceMutation.mutate()}
            >
              {importAttendanceMutation.isPending
                ? "Importing…"
                : "Import attendance"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
      <Dialog
        open={attendanceFilesOpen}
        onOpenChange={(open) => {
          if (
            !attachAttendanceFileMutation.isPending &&
            !removeAttendanceFileMutation.isPending
          ) {
            setAttendanceFilesOpen(open)
            if (!open) setAttendanceAttachmentFiles([])
          }
        }}
      >
        <DialogContent className="max-h-[85vh] overflow-y-auto sm:max-w-2xl">
          <DialogHeader>
            <DialogTitle>Attendance files</DialogTitle>
            <DialogDescription>
              {selectedSession
                ? `Files for ${eventDayLabel(selectedSession)}. Add a sign-in sheet or other attendance evidence.`
                : "Choose one event day to view its attendance files."}
            </DialogDescription>
          </DialogHeader>
          {attendanceAttachmentsQuery.isPending ? (
            <div className="space-y-2" aria-label="Loading attendance files">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
            </div>
          ) : attendanceAttachmentsQuery.isError ? (
            <div role="alert" className="space-y-2">
              <p className="text-sm text-muted-foreground">
                Could not load the attendance files.
              </p>
              <Button
                type="button"
                variant="outline"
                onClick={() => void attendanceAttachmentsQuery.refetch()}
              >
                Retry
              </Button>
            </div>
          ) : (
            <div className="space-y-2">
              {attendanceAttachmentsQuery.data?.length ? (
                attendanceAttachmentsQuery.data.map((attachment) => (
                  <div
                    key={attachment.file_id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-lg border p-3"
                  >
                    <div className="flex min-w-0 items-center gap-2">
                      <FileSpreadsheet className="size-4 shrink-0 text-muted-foreground" />
                      <div className="min-w-0">
                        <p className="truncate text-sm font-medium">
                          {safeDisplayFilename(attachment.original_filename)}
                        </p>
                        <p className="text-xs text-muted-foreground">
                          {formatFileSize(attachment.size_bytes)} · Added{" "}
                          {dateLabel(attachment.uploaded_at)}
                        </p>
                      </div>
                    </div>
                    <div className="flex shrink-0 items-center gap-2">
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        onClick={() =>
                          void downloadAttendanceFile(attachment.file_id)
                        }
                      >
                        <Download className="size-4" />
                        Download
                      </Button>
                      {canRecord && (
                        <Button
                          type="button"
                          size="icon"
                          variant="outline"
                          aria-label={`Remove ${safeDisplayFilename(attachment.original_filename)}`}
                          disabled={removeAttendanceFileMutation.isPending}
                          onClick={() =>
                            setAttachmentToRemove({
                              fileId: attachment.file_id,
                              filename: safeDisplayFilename(
                                attachment.original_filename
                              ),
                            })
                          }
                        >
                          <Trash2 className="size-4" />
                        </Button>
                      )}
                    </div>
                  </div>
                ))
              ) : (
                <p className="rounded-lg border p-4 text-sm text-muted-foreground">
                  No files have been added for this event day.
                </p>
              )}
            </div>
          )}
          {canRecord && access.can("files.upload") && (
            <div className="space-y-3 border-t pt-4">
              <div>
                <h3 className="font-medium">Add attendance files</h3>
                <p className="text-sm text-muted-foreground">
                  {remainingAttendanceAttachmentSlots} more{" "}
                  {remainingAttendanceAttachmentSlots === 1 ? "file" : "files"}{" "}
                  can be added to this event day (
                  {MAX_ATTENDANCE_ATTACHMENT_FILES} maximum).
                </p>
              </div>
              {remainingAttendanceAttachmentSlots > 0 ? (
                <FileUploadPicker
                  files={attendanceAttachmentFiles}
                  onChange={setAttendanceAttachmentFiles}
                  disabled={
                    attachAttendanceFileMutation.isPending ||
                    attendanceAttachmentsQuery.isPending ||
                    attendanceAttachmentsQuery.isError
                  }
                  maxFiles={remainingAttendanceAttachmentSlots}
                  maxSizeBytes={10 * 1024 * 1024}
                  mimeTypes={["application/pdf", "image/png", "image/jpeg"]}
                  accept=".pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg"
                  typeDescription="PDF, PNG or JPEG"
                />
              ) : (
                <p className="rounded-lg border p-3 text-sm text-muted-foreground">
                  This event day has reached its 20-file limit. Remove a file
                  before adding another.
                </p>
              )}
              <div className="flex justify-end">
                <Button
                  type="button"
                  disabled={
                    !attendanceAttachmentFiles.length ||
                    attachAttendanceFileMutation.isPending
                  }
                  onClick={() => {
                    if (!selectedSessionId) return
                    attachAttendanceFileMutation.mutate({
                      sessionId: selectedSessionId,
                      files: [...attendanceAttachmentFiles],
                    })
                  }}
                >
                  <Upload className="size-4" />
                  {attachAttendanceFileMutation.isPending
                    ? "Uploading files…"
                    : "Upload files"}
                </Button>
              </div>
            </div>
          )}
        </DialogContent>
      </Dialog>
      <AlertDialog
        open={attachmentToRemove !== null}
        onOpenChange={(open) => {
          if (!removeAttendanceFileMutation.isPending && !open)
            setAttachmentToRemove(null)
        }}
      >
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>Remove this attendance file?</AlertDialogTitle>
            <AlertDialogDescription>
              {attachmentToRemove?.filename} will be removed from this event
              day.
            </AlertDialogDescription>
            <div className="flex justify-end gap-2">
              <AlertDialogCancel
                render={
                  <Button
                    variant="outline"
                    disabled={removeAttendanceFileMutation.isPending}
                  />
                }
              >
                Keep file
              </AlertDialogCancel>
              <Button
                variant="destructive"
                disabled={removeAttendanceFileMutation.isPending}
                onClick={() => {
                  if (!selectedSessionId || !attachmentToRemove) return
                  removeAttendanceFileMutation.mutate({
                    sessionId: selectedSessionId,
                    fileId: attachmentToRemove.fileId,
                  })
                }}
              >
                {removeAttendanceFileMutation.isPending
                  ? "Removing…"
                  : "Remove file"}
              </Button>
            </div>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
      <AlertDialog
        open={bulkActionDialog !== null}
        onOpenChange={(open) => {
          if (!bulkAttendanceMutation.isPending && !open)
            setBulkActionDialog(null)
        }}
      >
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>
              Mark {selectedOnPage} participants as{" "}
              {bulkActionDialog?.toLowerCase()} for{" "}
              {selectedSession ? eventDayLabel(selectedSession) : "this event"}?
            </AlertDialogTitle>
            <AlertDialogDescription>
              This updates attendance for the selected participants on this page
              {selectedSession ? ` for ${eventDayLabel(selectedSession)}` : ""}.
              You can review individual records afterward.
            </AlertDialogDescription>
            <div className="flex justify-end gap-2">
              <AlertDialogCancel
                render={
                  <Button
                    variant="outline"
                    disabled={bulkAttendanceMutation.isPending}
                  />
                }
              >
                Go back
              </AlertDialogCancel>
              <Button
                disabled={
                  !bulkActionDialog ||
                  !selectedOnPage ||
                  selectionBusy ||
                  (bulkActionDialog === "ABSENT" &&
                    !(sessionMode ? sessionEnded : eventStatus === "COMPLETED"))
                }
                onClick={() => {
                  if (bulkActionDialog) {
                    bulkAttendanceMutation.mutate({
                      registrationIds: selectedOnPageIds,
                      action: bulkActionDialog,
                      sessionId: selectedSession?.id,
                    })
                  }
                }}
              >
                {bulkAttendanceMutation.isPending ? "Saving…" : "Confirm"}
              </Button>
            </div>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
    </section>
  )
}
