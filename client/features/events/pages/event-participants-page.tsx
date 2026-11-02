"use client"

import { useState } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import {
  ArrowLeft,
  CheckCircle2,
  ChevronDown,
  ListChecks,
  Info,
  ListFilter,
  EllipsisVertical,
  Search,
  XCircle,
  UsersRound,
} from "lucide-react"
import Link from "next/link"
import { toast } from "sonner"

import { ListEmptyState } from "@/components/empty-state"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Separator } from "@/components/ui/separator"
import { Label } from "@/components/ui/label"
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
import {
  useEvent,
  useEventParticipants,
} from "@/features/events/hooks/use-events"
import {
  eventKeys,
  bulkUpdateParticipantAttendance,
} from "@/features/events/api/events-api"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { userInitials } from "@/features/users/lib/user-identity"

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
  const [search, setSearch] = useState("")
  const [attendance, setAttendance] = useState("ALL")
  const [registrationStatus, setRegistrationStatus] = useState("ALL")
  const [page, setPage] = useState(1)
  const [selectedIds, setSelectedIds] = useState<string[]>([])
  const [bulkActionDialog, setBulkActionDialog] = useState<
    "PRESENT" | "ABSENT" | null
  >(null)
  const eventQuery = useEvent(eventId)
  const rowsQuery = useEventParticipants(
    eventId,
    page,
    search,
    attendance,
    registrationStatus
  )
  const queryClient = useQueryClient()
  const access = usePermissions()
  const bulkAttendanceMutation = useMutation({
    mutationFn: ({
      registrationIds,
      action,
    }: {
      registrationIds: string[]
      action: "PRESENT" | "ABSENT"
    }) => bulkUpdateParticipantAttendance(eventId, registrationIds, action),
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
  const rows = rowsQuery.data?.data ?? []
  const meta = rowsQuery.data?.meta
  const hasActiveFilters = Boolean(
    search.trim() || registrationStatus !== "ALL" || attendance !== "ALL"
  )
  const eventStatus = eventQuery.data?.status
  const attendanceActionsOpen = eventStatus === "OPEN" || eventStatus === "FULL"
  const canBulkMark =
    access.can("checkins.record") &&
    (attendanceActionsOpen || eventStatus === "COMPLETED")
  const selectableRows = rows.filter(
    (row) =>
      row.status === "REGISTERED" &&
      (attendanceActionsOpen ||
        (eventStatus === "COMPLETED" && row.attendance_review_required))
  )
  const selectedOnPage = selectableRows.filter((row) =>
    selectedIds.includes(row.id)
  ).length
  const allSelectableSelected =
    selectableRows.length > 0 && selectedOnPage === selectableRows.length
  const someSelectableSelected = selectedOnPage > 0 && !allSelectableSelected
  const setPageSelection = (checked: boolean) =>
    setSelectedIds((current) => {
      const pageIds = new Set(selectableRows.map((row) => row.id))
      const otherPageIds = current.filter((id) => !pageIds.has(id))
      return checked
        ? [...otherPageIds, ...selectableRows.map((row) => row.id)]
        : otherPageIds
    })

  return (
    <section
      className={
        embedded
          ? "w-full min-w-0"
          : "mx-auto w-full max-w-[1500px] min-w-0 p-5 sm:p-7 lg:p-8"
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
        <AlertTitle>How to use this roster</AlertTitle>
        <AlertDescription>
          Review event registrations here. While the event is open, record
          check-in when a volunteer arrives and check-out when they leave. After
          the event is completed, resolve any attendance record marked{" "}
          <strong>Needs review</strong> as Present or Absent.
        </AlertDescription>
      </Alert>
      {eventQuery.data && (
        <div className="mb-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
          <Card className="gap-2 border border-border p-4 shadow-none ring-0">
            <CardHeader className="p-0">
              <CardTitle className="text-sm font-normal text-muted-foreground">
                Registered volunteers
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-1 p-0">
              <p className="text-2xl font-semibold">
                {eventQuery.data.registered_count}
              </p>
              <p className="text-xs text-muted-foreground">
                Currently registered for this event
              </p>
            </CardContent>
          </Card>
          <Card className="gap-2 border border-border p-4 shadow-none ring-0">
            <CardHeader className="p-0">
              <CardTitle className="text-sm font-normal text-muted-foreground">
                Present
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-1 p-0">
              <p className="text-2xl font-semibold">
                {eventQuery.data.participated_count}
              </p>
              <p className="text-xs text-muted-foreground">
                Participants marked Present
              </p>
            </CardContent>
          </Card>
          <Card className="gap-2 border border-border p-4 shadow-none ring-0">
            <CardHeader className="p-0">
              <CardTitle className="text-sm font-normal text-muted-foreground">
                Absent
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-1 p-0">
              <p className="text-2xl font-semibold">
                {eventQuery.data.absent_count}
              </p>
              <p className="text-xs text-muted-foreground">
                Participants marked Absent
              </p>
            </CardContent>
          </Card>
          <Card className="gap-2 border border-border p-4 shadow-none ring-0">
            <CardHeader className="p-0">
              <CardTitle className="text-sm font-normal text-muted-foreground">
                Needs review
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-1 p-0">
              <p className="text-2xl font-semibold">
                {eventQuery.data.attendance_review_count}
              </p>
              <p className="text-xs text-muted-foreground">
                Attendance records to review
              </p>
            </CardContent>
          </Card>
          <Card className="gap-2 border border-border p-4 shadow-none ring-0">
            <CardHeader className="p-0">
              <CardTitle className="text-sm font-normal text-muted-foreground">
                Withdrawn
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-1 p-0">
              <p className="text-2xl font-semibold">
                {eventQuery.data.withdrawn_count}
              </p>
              <p className="text-xs text-muted-foreground">
                Volunteers who withdrew
              </p>
            </CardContent>
          </Card>
        </div>
      )}
      <Card className="mb-4 gap-0 border border-border p-4 shadow-none ring-0">
        <div className="flex items-center gap-2 text-sm font-medium">
          <ListFilter className="size-4 text-muted-foreground" />
          Find participants
        </div>
        <div className="mt-3 flex flex-col gap-3 lg:flex-row lg:flex-wrap lg:items-center">
          <div className="w-full min-w-0 flex-1">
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
          <div className="w-full lg:w-52">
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
                if (value === "CANCELLED") setAttendance("ALL")
                setPage(1)
                setSelectedIds([])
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
          <div className="w-full lg:w-52">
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
            <div className="flex items-center">
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() => {
                  setSearch("")
                  setRegistrationStatus("ALL")
                  setAttendance("ALL")
                  setPage(1)
                  setSelectedIds([])
                }}
              >
                Clear filters
              </Button>
            </div>
          )}
          {canBulkMark && selectableRows.length > 0 && (
            <DropdownMenu>
              <DropdownMenuTrigger
                render={
                  <Button
                    variant="outline"
                    className="shrink-0 bg-muted/40"
                    disabled={
                      !selectedOnPage || bulkAttendanceMutation.isPending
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
                <DropdownMenuItem onClick={() => setBulkActionDialog("ABSENT")}>
                  <XCircle />
                  Mark selected absent
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          )}
        </div>
        {(registrationStatus === "CANCELLED" || hasActiveFilters) && (
          <>
            <Separator className="my-3" />
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
              {registrationStatus === "CANCELLED" ? (
                <p>
                  Attendance filtering is unavailable for withdrawn
                  registrations.
                </p>
              ) : null}
              {hasActiveFilters && (
                <p aria-live="polite">{meta?.total_items ?? 0} matches</p>
              )}
            </div>
          </>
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
            page > 1
          )}
          onReset={() => {
            setSearch("")
            setRegistrationStatus("ALL")
            setAttendance("ALL")
            setPage(1)
          }}
        />
      ) : (
        <>
          <div className="overflow-hidden rounded-xl border bg-card">
            <div className="overflow-x-auto">
              <Table className="w-full min-w-[900px] table-fixed xl:min-w-0">
                <TableHeader>
                  <TableRow className="bg-muted/50">
                    <TableHead className="w-[38%]">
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
                    <TableHead className="w-[22%]">Attendance status</TableHead>
                    <TableHead className="w-[17%]">Checked in</TableHead>
                    <TableHead className="w-[17%]">Checked out</TableHead>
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
                      <TableCell className="py-3">
                        <Badge
                          variant={
                            row.status === "CANCELLED"
                              ? "inactive"
                              : row.attendance_review_required
                                ? "outline"
                                : row.attendance_status === "PRESENT"
                                  ? "active"
                                  : row.attendance_status === "ABSENT"
                                    ? "destructive"
                                    : "outline"
                          }
                        >
                          {row.status === "CANCELLED"
                            ? "Withdrawn"
                            : row.attendance_review_required
                              ? "Needs review"
                              : row.attendance_status === "NOT_MARKED"
                                ? "Not marked"
                                : row.attendance_status === "PRESENT"
                                  ? "Present"
                                  : "Absent"}
                        </Badge>
                      </TableCell>
                      <TableCell className="py-3 text-sm">
                        {dateLabel(row.check_in_at)}
                      </TableCell>
                      <TableCell className="py-3 text-sm">
                        {dateLabel(row.check_out_at)}
                      </TableCell>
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
                              View participant details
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
              Mark {selectedOnPage} participants{" "}
              {bulkActionDialog?.toLowerCase()}?
            </AlertDialogTitle>
            <AlertDialogDescription>
              This applies to the selected participants on this page only. You
              can review or change individual records afterward.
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
