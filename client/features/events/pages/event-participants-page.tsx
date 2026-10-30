"use client"

import { useState } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { ArrowLeft, Search, UsersRound } from "lucide-react"
import Link from "next/link"
import { toast } from "sonner"

import { ListEmptyState } from "@/components/empty-state"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet"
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
  updateParticipantAttendance,
  type EventParticipant,
} from "@/features/events/api/events-api"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"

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
  const [withdrawnParticipant, setWithdrawnParticipant] =
    useState<EventParticipant | null>(null)
  const [page, setPage] = useState(1)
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
  const attendanceMutation = useMutation({
    mutationFn: ({
      row,
      action,
    }: {
      row: EventParticipant
      action: "PRESENT" | "ABSENT" | "NOT_MARKED" | "CHECK_IN" | "CHECK_OUT"
    }) => updateParticipantAttendance(eventId, row.id, action),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: eventKeys.all })
      toast.success("Attendance updated.")
    },
    onError: (error: Error) =>
      toast.error(error.message || "Could not update attendance."),
  })
  const rows = rowsQuery.data?.data ?? []
  const meta = rowsQuery.data?.meta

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
              {eventQuery.data?.title} ·{" "}
              {eventQuery.data?.registered_count ?? 0} registered ·{" "}
              {eventQuery.data?.participated_count ?? 0} participated
            </p>
          )}
        </div>
      )}
      <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:flex-wrap">
        <div className="w-full space-y-1 sm:max-w-md">
          <Label htmlFor="event-participant-search">Search volunteers</Label>
          <div className="relative">
            <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
            <Input
              id="event-participant-search"
              value={search}
              onChange={(event) => {
                setSearch(event.target.value)
                setPage(1)
              }}
              placeholder="Name or email"
              className="pl-9"
            />
          </div>
        </div>
        <div className="w-full space-y-1 sm:w-52">
          <Label htmlFor="event-registration-filter">Registration</Label>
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
            }}
          >
            <SelectTrigger id="event-registration-filter" className="w-full">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="ALL">All registrations</SelectItem>
              <SelectItem value="REGISTERED">Registered</SelectItem>
              <SelectItem value="CANCELLED">Withdrawn</SelectItem>
            </SelectContent>
          </Select>
        </div>
        <div className="w-full space-y-1 sm:w-56">
          <Label htmlFor="event-attendance-filter">
            Attendance (registered only)
          </Label>
          <Select
            items={[
              { value: "ALL", label: "All attendance" },
              { value: "PRESENT", label: "Present" },
              { value: "ABSENT", label: "Absent" },
              { value: "NOT_MARKED", label: "Not marked" },
            ]}
            value={attendance}
            disabled={registrationStatus === "CANCELLED"}
            onValueChange={(value) => {
              setAttendance(value ?? "ALL")
              setPage(1)
            }}
          >
            <SelectTrigger id="event-attendance-filter" className="w-full">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="ALL">All attendance</SelectItem>
              <SelectItem value="PRESENT">Present</SelectItem>
              <SelectItem value="ABSENT">Absent</SelectItem>
              <SelectItem value="NOT_MARKED">Not marked</SelectItem>
            </SelectContent>
          </Select>
        </div>
      </div>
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
          title={"No participants yet"}
          description={
            "Volunteers will appear here once they register for this event."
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
        <div className="overflow-hidden rounded-xl border bg-card">
          <div className="overflow-x-auto">
            <Table className="w-full min-w-[1100px] xl:min-w-0">
              <TableHeader>
                <TableRow className="bg-muted/50">
                  <TableHead>Volunteer</TableHead>
                  <TableHead>Contact</TableHead>
                  <TableHead className="min-w-56">Registration</TableHead>
                  <TableHead>Check in</TableHead>
                  <TableHead>Check out</TableHead>
                  <TableHead>Attendance</TableHead>
                  <TableHead className="w-[250px]">Check-in tools</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {rows.map((row) => (
                  <TableRow key={row.id}>
                    <TableCell>
                      <p className="font-medium">{row.volunteer_name}</p>
                      <p className="text-xs text-muted-foreground">
                        {row.gender ?? ""}
                      </p>
                    </TableCell>
                    <TableCell>
                      <p>{row.email}</p>
                      <p className="text-xs text-muted-foreground">
                        {row.phone ?? "—"}
                      </p>
                    </TableCell>
                    <TableCell>
                      <Badge
                        variant={
                          row.status === "REGISTERED" ? "active" : "inactive"
                        }
                      >
                        {row.status === "REGISTERED"
                          ? "Registered"
                          : "Withdrawn"}
                      </Badge>
                      {row.status === "REGISTERED" && (
                        <p className="mt-2 text-xs text-muted-foreground">
                          Registered {dateLabel(row.registered_at)}
                        </p>
                      )}
                      {row.status === "CANCELLED" && (
                        <div className="mt-2 space-y-2">
                          <p className="text-xs text-muted-foreground">
                            {row.cancelled_at
                              ? `Withdrawn ${dateLabel(row.cancelled_at)}`
                              : "Withdrawn"}
                          </p>
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => setWithdrawnParticipant(row)}
                          >
                            View reason
                          </Button>
                        </div>
                      )}
                    </TableCell>
                    <TableCell>{dateLabel(row.check_in_at)}</TableCell>
                    <TableCell>{dateLabel(row.check_out_at)}</TableCell>
                    <TableCell>
                      {row.status === "REGISTERED" ? (
                        <Select
                          disabled={!access.can("checkins.record")}
                          value={row.attendance_status}
                          onValueChange={(value) => {
                            if (value)
                              attendanceMutation.mutate({
                                row,
                                action: value as
                                  "PRESENT" | "ABSENT" | "NOT_MARKED",
                              })
                          }}
                        >
                          <SelectTrigger className="w-36">
                            <SelectValue />
                          </SelectTrigger>
                          <SelectContent>
                            <SelectItem value="NOT_MARKED">
                              Not marked
                            </SelectItem>
                            <SelectItem value="PRESENT">Present</SelectItem>
                            <SelectItem value="ABSENT">Absent</SelectItem>
                          </SelectContent>
                        </Select>
                      ) : (
                        <span className="text-muted-foreground">—</span>
                      )}
                    </TableCell>
                    <TableCell>
                      {row.status === "REGISTERED" &&
                        access.can("checkins.record") && (
                          <div className="flex gap-2">
                            <Button
                              size="sm"
                              variant="outline"
                              disabled={attendanceMutation.isPending}
                              onClick={() =>
                                attendanceMutation.mutate({
                                  row,
                                  action: "CHECK_IN",
                                })
                              }
                            >
                              Check in
                            </Button>
                            <Button
                              size="sm"
                              variant="outline"
                              disabled={
                                attendanceMutation.isPending || !row.check_in_at
                              }
                              onClick={() =>
                                attendanceMutation.mutate({
                                  row,
                                  action: "CHECK_OUT",
                                })
                              }
                            >
                              Check out
                            </Button>
                          </div>
                        )}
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
              onPageChange={setPage}
            />
          )}
        </div>
      )}
      <Sheet
        open={withdrawnParticipant !== null}
        onOpenChange={(open) => {
          if (!open) setWithdrawnParticipant(null)
        }}
      >
        <SheetContent className="w-full! gap-0 sm:max-w-md!">
          <SheetHeader className="border-b pr-12">
            <SheetTitle>Withdrawal reason</SheetTitle>
            <SheetDescription>
              {withdrawnParticipant?.volunteer_name}
              {withdrawnParticipant?.cancelled_at
                ? ` withdrew on ${dateLabel(withdrawnParticipant.cancelled_at)}.`
                : " withdrew from this event."}
            </SheetDescription>
          </SheetHeader>
          <div className="min-h-0 overflow-y-auto p-4">
            <p className="break-words whitespace-pre-wrap">
              {withdrawnParticipant?.cancellation_reason ||
                "No reason recorded."}
            </p>
          </div>
        </SheetContent>
      </Sheet>
    </section>
  )
}
