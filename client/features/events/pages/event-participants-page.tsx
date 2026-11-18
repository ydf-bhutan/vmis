"use client"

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
  Search,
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
import { Button } from "@/components/ui/button"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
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
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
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
  useEventSessionAttendanceAttachments,
  useEventSessionAttendanceSummary,
} from "@/features/events/hooks/use-events"
import {
  eventKeys,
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
  const rowsQuery = useEventParticipants(
    eventId,
    page,
    search,
    attendance,
    registrationStatus,
    selectedSessionId ?? "ALL"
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
      await queryClient.invalidateQueries({ queryKey: eventKeys.all })
      toast.success(
        `${result.updated_count} participants marked ${result.action.toLowerCase()}.`
      )
    },
    onError: (error: Error) =>
      toast.error(error.message || "Could not update attendance."),
  })
  const importAttendanceMutation = useMutation({
    mutationFn: async () => {
      if (!selectedSessionId || !importFile)
        throw new Error("Choose an event day and an attendance file")
      return importEventParticipantAttendance(
        eventId,
        selectedSessionId,
        importFile
      )
    },
    onSuccess: async (result) => {
      setImportDialogOpen(false)
      setImportFile(null)
      setSelectedIds([])
      await queryClient.invalidateQueries({ queryKey: eventKeys.all })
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
  const canBulkMark =
    access.can("checkins.record") &&
    (sessionMode
      ? Boolean(
          selectedSession &&
          sessionStarted &&
          (attendanceActionsOpen || eventStatus === "COMPLETED")
        )
      : attendanceActionsOpen || eventStatus === "COMPLETED")
  const selectableRows = rows.filter(
    (row) =>
      row.status === "REGISTERED" &&
      (sessionMode
        ? Boolean(
            selectedSession &&
            sessionStarted &&
            (attendanceActionsOpen ||
              (eventStatus === "COMPLETED" &&
                row.session_attendance.some(
                  (item) =>
                    item.session_id === selectedSession.id &&
                    item.attendance_review_required
                )))
          )
        : attendanceActionsOpen ||
          (eventStatus === "COMPLETED" && row.attendance_review_required))
  )
  const selectedOnPage = selectableRows.filter((row) =>
    selectedIds.includes(row.id)
  ).length
  const allSelectableSelected =
    selectableRows.length > 0 && selectedOnPage === selectableRows.length
  const someSelectableSelected = selectedOnPage > 0 && !allSelectableSelected
  const setPageSelection = (checked: boolean) =>
    setSelectedIds(checked ? selectableRows.map((row) => row.id) : [])
  const summaryCards = eventQuery.data
    ? selectedSession
      ? [
          {
            label: "Registered volunteers",
            value: sessionSummaryQuery.data?.registered_count ?? "—",
          },
          {
            label: "Present",
            value: sessionSummaryQuery.data?.present_count ?? "—",
          },
          {
            label: "Absent",
            value: sessionSummaryQuery.data?.absent_count ?? "—",
          },
          {
            label: "Not marked",
            value: sessionSummaryQuery.data?.not_marked_count ?? "—",
          },
          {
            label: "Needs review",
            value: sessionSummaryQuery.data?.review_count ?? "—",
          },
        ]
      : [
          {
            label: "Registered volunteers",
            value: eventQuery.data.registered_count,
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
            label: "Volunteers needing review",
            value: eventQuery.data.attendance_review_count,
          },
          {
            label: "Withdrawn volunteers",
            value: eventQuery.data.withdrawn_count,
          },
        ]
    : []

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
      <Alert className="mb-5">
        <Info />
        <AlertTitle>Participant and attendance roster</AlertTitle>
        <AlertDescription>
          Choose a day to view check-in, check-out, and attendance. Bulk changes
          apply to the selected day. Withdrawn volunteers remain in the roster;
          after the event, resolve attendance marked{" "}
          <strong>Needs review</strong>.
        </AlertDescription>
      </Alert>
      {summaryCards.length > 0 && (
        <>
          <p className="mb-2 text-xs text-muted-foreground">
            {selectedSession
              ? `Attendance for ${eventDayLabel(selectedSession)}`
              : "Attendance across the event"}
          </p>
          <div className="mb-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
            {summaryCards.map((item) => (
              <Card
                key={item.label}
                className="gap-2 border border-border p-4 shadow-none ring-0"
              >
                <CardHeader className="p-0">
                  <CardTitle className="text-sm font-normal text-muted-foreground">
                    {item.label}
                  </CardTitle>
                </CardHeader>
                <CardContent className="p-0">
                  <p className="text-2xl font-semibold">{item.value}</p>
                </CardContent>
              </Card>
            ))}
          </div>
        </>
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
          <div className="grid min-w-0 gap-3 md:grid-cols-2 xl:grid-cols-[minmax(18rem,1fr)_14rem_14rem_auto] xl:items-end">
            <div className="min-w-0 md:col-span-2 xl:col-span-1">
              <Label className="sr-only" htmlFor="event-participant-search">
                Search by name or email
              </Label>
              <div className="relative">
                <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
                <Input
                  id="event-participant-search"
                  aria-label="Search by name or email"
                  value={search}
                  onChange={(event) => {
                    setSearch(event.target.value)
                    setPage(1)
                    setSelectedIds([])
                  }}
                  placeholder="Search by name or email"
                  className="pl-9"
                />
              </div>
            </div>
            <div className="min-w-0">
              <Label className="sr-only" htmlFor="event-registration-filter">
                Filter by registration status
              </Label>
              <Select
                items={[
                  { value: "ALL", label: "All registrations" },
                  { value: "REGISTERED", label: "Registered" },
                  { value: "CANCELLED", label: "Withdrawn" },
                ]}
                value={registrationStatus}
                onValueChange={(value) => {
                  setRegistrationStatus(value ?? "ALL")
                  if (value === "CANCELLED") {
                    setAttendance("ALL")
                    setSessionId("ALL")
                  }
                  setPage(1)
                  setSelectedIds([])
                  setBulkActionDialog(null)
                }}
              >
                <SelectTrigger
                  id="event-registration-filter"
                  aria-label="Filter by registration status"
                  className="w-full"
                >
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="ALL">All registrations</SelectItem>
                  <SelectItem value="REGISTERED">Registered</SelectItem>
                  <SelectItem value="CANCELLED">Withdrawn</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div className="min-w-0">
              <Label className="sr-only" htmlFor="event-attendance-filter">
                Filter by attendance
              </Label>
              <Select
                items={[
                  { value: "ALL", label: "All attendance" },
                  { value: "PRESENT", label: "Present" },
                  { value: "ABSENT", label: "Absent" },
                  { value: "REVIEW_REQUIRED", label: "Needs review" },
                  { value: "NOT_MARKED", label: "Not marked" },
                ]}
                value={attendance}
                disabled={registrationStatus === "CANCELLED"}
                onValueChange={(value) => {
                  setAttendance(value ?? "ALL")
                  setPage(1)
                  setSelectedIds([])
                }}
              >
                <SelectTrigger
                  id="event-attendance-filter"
                  aria-label="Filter by attendance"
                  className="w-full"
                >
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="ALL">All attendance</SelectItem>
                  <SelectItem value="PRESENT">Present</SelectItem>
                  <SelectItem value="ABSENT">Absent</SelectItem>
                  <SelectItem value="REVIEW_REQUIRED">Needs review</SelectItem>
                  <SelectItem value="NOT_MARKED">Not marked</SelectItem>
                </SelectContent>
              </Select>
            </div>
            {hasActiveFilters && (
              <div className="flex items-end">
                <Button
                  type="button"
                  className="w-full xl:w-auto"
                  variant="outline"
                  onClick={() => {
                    setSearch("")
                    setRegistrationStatus("ALL")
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
              </div>
            )}
          </div>
          <div className="flex flex-col gap-4 border-t pt-4 lg:flex-row lg:items-center lg:justify-between">
            {access.can("checkins.record") && (
              <DropdownMenu>
                <DropdownMenuTrigger
                  render={
                    <Button
                      type="button"
                      variant="outline"
                      className="shrink-0"
                      disabled={
                        !canBulkMark ||
                        selectedOnPage === 0 ||
                        bulkAttendanceMutation.isPending
                      }
                    />
                  }
                >
                  <ListChecks className="size-4" />
                  Bulk actions ({selectedOnPage})
                  <ChevronDown className="size-4" />
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end" className="w-56">
                  <DropdownMenuItem
                    onClick={() => setBulkActionDialog("PRESENT")}
                  >
                    <CheckCircle2 />
                    Mark selected present
                  </DropdownMenuItem>
                  <DropdownMenuItem
                    disabled={sessionMode && !sessionEnded}
                    onClick={() => setBulkActionDialog("ABSENT")}
                  >
                    <XCircle />
                    Mark selected absent
                  </DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
            )}
            <div className="flex flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-center lg:justify-end">
              <DropdownMenu>
                <DropdownMenuTrigger
                  render={
                    <Button
                      type="button"
                      variant="outline"
                      className="w-full sm:w-auto"
                      disabled={exportingFormat !== null}
                    />
                  }
                >
                  <Download className="size-4" />
                  {exportingFormat ? "Preparing export…" : "Export"}
                  <ChevronDown className="size-4" />
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end" className="w-48">
                  <DropdownMenuItem onClick={() => void downloadRoster("xlsx")}>
                    <FileSpreadsheet />
                    Excel workbook (.xlsx)
                  </DropdownMenuItem>
                  <DropdownMenuItem onClick={() => void downloadRoster("csv")}>
                    <Download />
                    CSV file (.csv)
                  </DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
              {access.can("checkins.record") && (
                <>
                  <Button
                    type="button"
                    variant="outline"
                    className="w-full sm:w-auto"
                    disabled={
                      !selectedSession || importAttendanceMutation.isPending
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
                className="w-full sm:w-auto"
                disabled={!selectedSession}
                onClick={() => setAttendanceFilesOpen(true)}
              >
                <Paperclip className="size-4" />
                Attendance files
              </Button>
            </div>
          </div>
        </div>
        {access.can("checkins.record") && selectedOnPage === 0 && (
          <p className="mt-2 text-xs text-muted-foreground">
            {allDaysSelected
              ? "Choose Single day to import attendance, manage attendance files, or select volunteers for bulk attendance."
              : selectedSession && !sessionStarted
                ? "Bulk attendance is available when this event day starts."
                : "Select volunteers in the table to enable bulk attendance."}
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
        <div className="space-y-3 rounded-xl border bg-card p-5">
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
          <div className="overflow-hidden rounded-xl border bg-card">
            <div className="overflow-x-auto">
              <Table className="w-full min-w-[900px] table-fixed xl:min-w-0">
                <TableHeader>
                  <TableRow className="bg-muted/50">
                    <TableHead
                      className={allDaysSelected ? "w-[35%]" : "w-[28%]"}
                    >
                      <div className="flex items-center gap-3">
                        {canBulkMark && selectableRows.length > 0 && (
                          <Checkbox
                            aria-label="Select all eligible participants on this page"
                            checked={allSelectableSelected}
                            indeterminate={someSelectableSelected}
                            aria-checked={
                              someSelectableSelected
                                ? "mixed"
                                : allSelectableSelected
                            }
                            onCheckedChange={setPageSelection}
                          />
                        )}
                        <span>Volunteer</span>
                      </div>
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
                    <TableHead className="w-[6%] text-right">Actions</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {rows.map((row) => (
                    <TableRow key={row.id} className="align-middle">
                      <TableCell className="py-3">
                        <div className="flex min-w-0 items-center gap-3">
                          {canBulkMark &&
                          selectableRows.some((item) => item.id === row.id) ? (
                            <Checkbox
                              aria-label={`Select ${row.volunteer_name}`}
                              checked={selectedIds.includes(row.id)}
                              onCheckedChange={(checked) =>
                                setSelectedIds((current) =>
                                  checked
                                    ? [...current, row.id]
                                    : current.filter((id) => id !== row.id)
                                )
                              }
                            />
                          ) : (
                            <span
                              className="size-4 shrink-0"
                              aria-hidden="true"
                            />
                          )}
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
                            <p
                              className="truncate font-medium"
                              title={row.volunteer_name}
                            >
                              {row.volunteer_name}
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
                          <TableCell className="py-3">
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
                          <TableCell className="py-3">
                            {row.status === "CANCELLED"
                              ? "—"
                              : (() => {
                                  const hours = row.session_attendance
                                    .filter(
                                      (item) =>
                                        item.attendance_status === "PRESENT" &&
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
                          <TableCell className="py-3">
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
                          <TableCell className="py-3 text-sm">
                            {dateLabel(
                              selectedSession
                                ? (row.session_attendance.find(
                                    (item) =>
                                      item.session_id === selectedSession.id
                                  )?.check_in_at ?? null)
                                : row.check_in_at
                            )}
                          </TableCell>
                          <TableCell className="py-3 text-sm">
                            {dateLabel(
                              selectedSession
                                ? (row.session_attendance.find(
                                    (item) =>
                                      item.session_id === selectedSession.id
                                  )?.check_out_at ?? null)
                                : row.check_out_at
                            )}
                          </TableCell>
                          <TableCell className="py-3">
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
                      <TableCell className="py-3 text-right">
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
                          <DropdownMenuContent align="end" className="w-56">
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
                                      item.session_id === selectedSession.id &&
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
            </div>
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
          </div>
        </>
      )}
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
                : "Choose one event day before importing attendance."}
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
                      {access.can("checkins.record") && (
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
          {access.can("checkins.record") && access.can("files.upload") && (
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
                disabled={!bulkActionDialog || bulkAttendanceMutation.isPending}
                onClick={() => {
                  if (bulkActionDialog) {
                    bulkAttendanceMutation.mutate({
                      registrationIds: selectableRows
                        .filter((row) => selectedIds.includes(row.id))
                        .map((row) => row.id),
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
