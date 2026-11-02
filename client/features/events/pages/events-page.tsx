"use client"

import { useState } from "react"
import Link from "next/link"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import {
  CalendarDays,
  Check,
  Clock3,
  EllipsisVertical,
  LoaderCircle,
  Plus,
  Search,
  UsersRound,
  X,
} from "lucide-react"
import { toast } from "sonner"

import { ListEmptyState } from "@/components/empty-state"
import { ListToolbar } from "@/components/list-toolbar"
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
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { Textarea } from "@/components/ui/textarea"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { countWords, richTextToPlainText } from "@/lib/description"
import {
  archiveEvent,
  cancelEvent,
  deleteEventDraft,
  eventKeys,
  reviewEvent,
  type EventRecord,
  type EventStatus,
} from "@/features/events/api/events-api"
import { useEvents, useEventSummary } from "@/features/events/hooks/use-events"
import { formatEventDate } from "@/features/events/lib/event-time"

type DialogAction = {
  kind: "REJECT" | "CANCEL" | "ARCHIVE" | "DELETE"
  event: EventRecord
} | null

const EVENT_CANCELLATION_REASON_WORD_LIMIT = 400
const EVENT_CANCELLATION_REASON_CHARACTER_LIMIT = 25_000

function durationLabel(event: EventRecord) {
  if (!event.start_at || !event.end_at) return "—"
  const hours = Math.max(
    0,
    (new Date(event.end_at).getTime() - new Date(event.start_at).getTime()) /
      3_600_000
  )
  return `${Number.isInteger(hours) ? hours : hours.toFixed(1)} hrs`
}
function statusLabel(status: EventStatus) {
  return status === "PENDING_APPROVAL"
    ? "Awaiting review"
    : status === "OPEN"
      ? "Open"
      : status.charAt(0) + status.slice(1).toLowerCase().replaceAll("_", " ")
}
function statusBadgeClass(status: EventStatus) {
  if (status === "OPEN") return "border-border bg-background text-foreground"
  if (status === "FULL")
    return "border-amber-200 bg-amber-100 text-amber-700 dark:border-amber-900 dark:bg-amber-950 dark:text-amber-300"
  if (status === "COMPLETED")
    return "border-transparent bg-muted text-muted-foreground"
  if (status === "PENDING_APPROVAL")
    return "border-amber-200 bg-amber-100 text-amber-700 dark:border-amber-900 dark:bg-amber-950 dark:text-amber-300"
  if (status === "REJECTED" || status === "CANCELLED")
    return "border-red-200 bg-red-100 text-red-700 dark:border-red-900 dark:bg-red-950 dark:text-red-300"
  return "border-border bg-muted/50 text-muted-foreground"
}

function eventDisplayStatus(event: EventRecord) {
  if (event.status === "PENDING_APPROVAL") return "Awaiting review"
  if (event.status === "REJECTED") return "Rejected"
  return statusLabel(event.status)
}

export function EventsPage() {
  return (
    <PermissionGate permissions="events.read">
      <EventsContent />
    </PermissionGate>
  )
}

function EventsContent() {
  const access = usePermissions()
  const currentUser = useCurrentUser()
  const queryClient = useQueryClient()
  const [search, setSearch] = useState("")
  const [status, setStatus] = useState<EventStatus | "ALL">("ALL")
  const [approval, setApproval] = useState("ALL")
  const [page, setPage] = useState(1)
  const [action, setAction] = useState<DialogAction>(null)
  const [comment, setComment] = useState("")
  const [actionError, setActionError] = useState("")
  const filters = {
    page,
    page_size: 20,
    search,
    status,
    approval_status: approval as
      "ALL" | "NOT_SUBMITTED" | "PENDING" | "APPROVED" | "REJECTED",
    sort_by: "start_at" as const,
    sort_order: "asc" as const,
  }
  const eventsQuery = useEvents(filters)
  const summaryQuery = useEventSummary()
  const mutation = useMutation({
    mutationFn: async ({ kind, event }: Exclude<DialogAction, null>) => {
      if (kind === "REJECT")
        return reviewEvent(event.id, {
          decision: "REJECT",
          comment: comment.trim() || undefined,
        })
      if (kind === "CANCEL") return cancelEvent(event.id, comment.trim())
      if (kind === "ARCHIVE") return archiveEvent(event.id)
      await deleteEventDraft(event.id)
      return event
    },
    onSuccess: async (_result, variables) => {
      setAction(null)
      setComment("")
      setActionError("")
      toast.success(
        variables.kind === "REJECT"
          ? "Event rejected."
          : variables.kind === "CANCEL"
            ? "Event cancelled."
            : variables.kind === "ARCHIVE"
              ? "Event archived."
              : "Draft deleted."
      )
      await queryClient.invalidateQueries({ queryKey: eventKeys.all })
    },
    onError: (error) =>
      setActionError(
        error instanceof Error
          ? error.message
          : "Could not complete the event action."
      ),
  })
  const approveMutation = useMutation({
    mutationFn: (event: EventRecord) =>
      reviewEvent(event.id, { decision: "APPROVE" }),
    onSuccess: async () => {
      toast.success("Event approved and opened to its selected audience.")
      await queryClient.invalidateQueries({ queryKey: eventKeys.all })
    },
    onError: (error) => toast.error(error.message),
  })
  const records = eventsQuery.data?.data ?? []
  const totalPages = Math.max(1, eventsQuery.data?.meta.total_pages ?? 1)

  function openAction(
    kind: NonNullable<DialogAction>["kind"],
    event: EventRecord
  ) {
    setAction({ kind, event })
    setComment("")
    setActionError("")
  }
  function confirmAction() {
    if (!action) return
    if (action.kind === "CANCEL" && comment.trim().length < 3) {
      setActionError("Enter a cancellation reason of at least 3 characters.")
      return
    }
    if (
      action.kind === "CANCEL" &&
      countWords(comment) > EVENT_CANCELLATION_REASON_WORD_LIMIT
    ) {
      setActionError(
        `Cancellation reason must be ${EVENT_CANCELLATION_REASON_WORD_LIMIT} words or fewer.`
      )
      return
    }
    if (action.kind === "REJECT" && comment.trim().length < 3) {
      setActionError("Enter a review comment of at least 3 characters.")
      return
    }
    mutation.mutate(action)
  }

  return (
    <main className="mx-auto w-full max-w-[1500px] min-w-0 p-5 sm:p-7 lg:p-8">
      <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
        <div>
          <PageTitle icon={CalendarDays}>Manage Events</PageTitle>
          <p className="mt-1 text-sm text-muted-foreground">
            Review event schedules, volunteer requirements, and publication
            approvals.
          </p>
        </div>
      </div>

      <div className="mb-6 grid gap-3 sm:grid-cols-2 xl:grid-cols-6">
        {[
          {
            label: "Total events",
            value: summaryQuery.data?.total,
            icon: CalendarDays,
          },
          { label: "Open", value: summaryQuery.data?.open, icon: UsersRound },
          { label: "Full", value: summaryQuery.data?.full, icon: UsersRound },
          {
            label: "Awaiting review",
            value: summaryQuery.data?.awaiting_approval,
            icon: Clock3,
          },
          {
            label: "Completed",
            value: summaryQuery.data?.completed,
            icon: Check,
          },
          {
            label: "Total cancelled",
            value: summaryQuery.data?.cancelled,
            icon: X,
          },
        ].map(({ label, value, icon: Icon }) => (
          <div key={label} className="rounded-xl border bg-card p-4">
            <div className="flex items-center justify-between text-sm text-muted-foreground">
              <span>{label}</span>
              <Icon className="size-4" />
            </div>
            {summaryQuery.isPending ? (
              <Skeleton className="mt-3 h-7 w-12" />
            ) : (
              <p className="mt-3 text-2xl font-semibold tabular-nums">
                {value ?? "—"}
              </p>
            )}
          </div>
        ))}
      </div>

      <ListToolbar
        className="mb-4"
        actions={
          access.can("events.create") && (
            <Button
              nativeButton={false}
              render={<Link href="/dashboard/events/new" />}
              className="gap-2"
            >
              <Plus className="size-4" />
              Add event
            </Button>
          )
        }
      >
        <div className="relative w-full sm:w-[280px]">
          <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            value={search}
            onChange={(event) => {
              setSearch(event.target.value)
              setPage(1)
            }}
            placeholder="Search event, venue, type, or organiser"
            aria-label="Search events"
            className="bg-card pl-9"
          />
        </div>
        <Select
          value={status}
          onValueChange={(value) => {
            setStatus((value ?? "ALL") as EventStatus | "ALL")
            setPage(1)
          }}
          items={[
            { value: "ALL", label: "All statuses" },
            { value: "DRAFT", label: "Draft" },
            { value: "PENDING_APPROVAL", label: "Awaiting review" },
            { value: "OPEN", label: "Open" },
            { value: "FULL", label: "Full" },
            { value: "COMPLETED", label: "Completed" },
            { value: "CANCELLED", label: "Cancelled" },
            { value: "REJECTED", label: "Rejected" },
            { value: "ARCHIVED", label: "Archived" },
          ]}
        >
          <SelectTrigger className="w-full bg-card sm:w-44">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="ALL">All statuses</SelectItem>
            <SelectItem value="DRAFT">Draft</SelectItem>
            <SelectItem value="PENDING_APPROVAL">Awaiting review</SelectItem>
            <SelectItem value="OPEN">Open</SelectItem>
            <SelectItem value="FULL">Full</SelectItem>
            <SelectItem value="COMPLETED">Completed</SelectItem>
            <SelectItem value="CANCELLED">Cancelled</SelectItem>
            <SelectItem value="REJECTED">Rejected</SelectItem>
            <SelectItem value="ARCHIVED">Archived</SelectItem>
          </SelectContent>
        </Select>
        <Select
          value={approval}
          onValueChange={(value) => {
            setApproval(value ?? "ALL")
            setPage(1)
          }}
          items={[
            { value: "ALL", label: "All review states" },
            { value: "PENDING", label: "Awaiting review" },
            { value: "APPROVED", label: "Approved" },
            { value: "REJECTED", label: "Rejected" },
            { value: "NOT_SUBMITTED", label: "No review record" },
          ]}
        >
          <SelectTrigger className="w-full bg-card sm:w-44">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="ALL">All review states</SelectItem>
            <SelectItem value="PENDING">Awaiting review</SelectItem>
            <SelectItem value="APPROVED">Approved</SelectItem>
            <SelectItem value="REJECTED">Rejected</SelectItem>
            <SelectItem value="NOT_SUBMITTED">No review record</SelectItem>
          </SelectContent>
        </Select>
        <Button
          variant="outline"

          onClick={() => {
            setSearch("")
            setStatus("ALL")
            setApproval("ALL")
            setPage(1)
          }}
        >
          Clear filters
        </Button>
      </ListToolbar>
      {eventsQuery.isError ? (
        <div role="alert" className="rounded-xl border bg-card p-5">
          <p>{eventsQuery.error.message || "Could not load events."}</p>
          <Button
            variant="outline"
            className="mt-3"
            onClick={() => void eventsQuery.refetch()}
          >
            Retry
          </Button>
        </div>
      ) : eventsQuery.isPending ? (
        <div className="space-y-3 rounded-xl border bg-card p-5">
          {Array.from({ length: 7 }, (_, index) => (
            <Skeleton key={index} className="h-9 w-full" />
          ))}
        </div>
      ) : eventsQuery.data.data.length === 0 ? (
        <ListEmptyState
          icon={CalendarDays}
          title={"No events yet"}
          description={"Events will appear here once they have been created."}
          filtered={Boolean(
            search.trim() || status !== "ALL" || approval !== "ALL" || page > 1
          )}
          onReset={() => {
            setSearch("")
            setStatus("ALL")
            setApproval("ALL")
            setPage(1)
          }}
          createAction={
            access.can("events.create") && (
              <Button
                nativeButton={false}
                render={<Link href="/dashboard/events/new" />}
                className="gap-2"
              >
                <Plus className="size-4" />
                Add event
              </Button>
            )
          }
        />
      ) : (
        <div className="overflow-hidden rounded-xl border bg-card">
          <div className="overflow-x-auto">
            <Table className="min-w-[1050px]">
              <TableHeader>
                <TableRow className="bg-muted/50">
                  <TableHead>Event</TableHead>
                  <TableHead>Event type</TableHead>
                  <TableHead>Date & time</TableHead>
                  <TableHead>Location</TableHead>
                  <TableHead>Volunteers</TableHead>
                  <TableHead>Participated</TableHead>
                  <TableHead>Hours</TableHead>
                  <TableHead>Event status</TableHead>
                  <TableHead className="w-12 text-right">Action</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {records.map((event) => (
                  <TableRow key={event.id}>
                    <TableCell className="max-w-[250px]">
                      <Link
                        href={
                          event.status === "DRAFT" ||
                          (event.status === "REJECTED" &&
                            access.can("events.update") &&
                            currentUser.data?.id === event.created_by_user_id)
                            ? `/dashboard/events/${event.id}/edit`
                            : `/dashboard/events/${event.id}`
                        }
                        className="truncate font-medium hover:underline"
                      >
                        {event.title}
                      </Link>
                    </TableCell>
                    <TableCell>{event.event_type_name}</TableCell>
                    <TableCell className="whitespace-nowrap">
                      {formatEventDate(event.start_at, event.timezone_name)}
                    </TableCell>
                    <TableCell className="max-w-[180px]">
                      {event.venue_name ? (
                        <span
                          className="block truncate"
                          title={richTextToPlainText(event.venue_name)}
                        >
                          {richTextToPlainText(event.venue_name)}
                        </span>
                      ) : event.participation_format === "VIRTUAL" ? (
                        "Online"
                      ) : (
                        "—"
                      )}
                    </TableCell>
                    <TableCell>
                      {access.can("registrations.read") ? (
                        <Link
                          className="hover:underline"
                          href={`/dashboard/events/${event.id}/participants`}
                        >
                          {event.registered_count} / {event.capacity ?? "—"}
                        </Link>
                      ) : (
                        <>
                          {event.registered_count} / {event.capacity ?? "—"}
                        </>
                      )}
                    </TableCell>
                    <TableCell>{event.participated_count}</TableCell>
                    <TableCell>{durationLabel(event)}</TableCell>
                    <TableCell>
                      <Badge
                        variant="outline"
                        className={statusBadgeClass(event.status)}
                      >
                        {eventDisplayStatus(event)}
                      </Badge>
                    </TableCell>

                    <TableCell className="text-right">
                      <DropdownMenu>
                        <DropdownMenuTrigger
                          render={
                            <Button
                              variant="ghost"
                              size="icon-sm"
                              aria-label={`Actions for ${event.title}`}
                            />
                          }
                        >
                          <EllipsisVertical className="size-4" />
                        </DropdownMenuTrigger>
                        <DropdownMenuContent align="end">
                          {(event.status === "DRAFT" ||
                            (event.status === "REJECTED" &&
                              currentUser.data?.id ===
                                event.created_by_user_id)) &&
                            access.can("events.update") && (
                              <DropdownMenuItem
                                render={
                                  <Link
                                    href={`/dashboard/events/${event.id}/edit`}
                                  />
                                }
                              >
                                {event.status === "REJECTED"
                                  ? "Revise event"
                                  : "Edit draft"}
                              </DropdownMenuItem>
                            )}
                          {event.status === "PENDING_APPROVAL" &&
                            access.can("events.approve") && (
                              <>
                                <DropdownMenuItem
                                  disabled={approveMutation.isPending}
                                  onClick={() => approveMutation.mutate(event)}
                                >
                                  Approve event
                                </DropdownMenuItem>
                                <DropdownMenuItem
                                  onClick={() => openAction("REJECT", event)}
                                >
                                  Reject event
                                </DropdownMenuItem>
                              </>
                            )}
                          {["OPEN", "FULL", "PENDING_APPROVAL"].includes(
                            event.status
                          ) &&
                            access.can("events.cancel") && (
                              <DropdownMenuItem
                                onClick={() => openAction("CANCEL", event)}
                              >
                                Cancel event
                              </DropdownMenuItem>
                            )}
                          {["COMPLETED", "CANCELLED"].includes(event.status) &&
                            access.can("events.archive") && (
                              <DropdownMenuItem
                                onClick={() => openAction("ARCHIVE", event)}
                              >
                                Archive event
                              </DropdownMenuItem>
                            )}
                          {event.status === "DRAFT" &&
                            access.can("events.delete") && (
                              <>
                                <DropdownMenuSeparator />
                                <DropdownMenuItem
                                  variant="destructive"
                                  onClick={() => openAction("DELETE", event)}
                                >
                                  Delete draft
                                </DropdownMenuItem>
                              </>
                            )}
                          <DropdownMenuItem
                            render={
                              <Link href={`/dashboard/events/${event.id}`} />
                            }
                          >
                            View details
                          </DropdownMenuItem>
                          {!(
                            access.can("events.update") ||
                            access.can("events.approve") ||
                            access.can("events.cancel") ||
                            access.can("events.archive") ||
                            access.can("events.delete")
                          ) && (
                            <DropdownMenuItem disabled>
                              No management actions available
                            </DropdownMenuItem>
                          )}
                        </DropdownMenuContent>
                      </DropdownMenu>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
          <DataTablePagination
            page={Math.min(page, totalPages)}
            pageSize={eventsQuery.data.meta.page_size}
            totalItems={eventsQuery.data.meta.total_items}
            onPageChange={setPage}
          />
        </div>
      )}
      <AlertDialog
        open={Boolean(action)}
        onOpenChange={(open) => {
          if (!open && !mutation.isPending) setAction(null)
        }}
      >
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup
            className={
              action?.kind === "CANCEL"
                ? "max-w-3xl gap-6 rounded-2xl p-6 sm:p-8"
                : undefined
            }
          >
            <AlertDialogTitle
              className={
                action?.kind === "CANCEL" ? "text-xl sm:text-2xl" : undefined
              }
            >
              {action?.kind === "REJECT"
                ? "Reject this event?"
                : action?.kind === "CANCEL"
                  ? "Cancel this event?"
                  : action?.kind === "ARCHIVE"
                    ? "Archive this event?"
                    : "Delete this draft?"}
            </AlertDialogTitle>
            <AlertDialogDescription
              className={
                action?.kind === "CANCEL"
                  ? "text-base leading-relaxed sm:text-lg"
                  : undefined
              }
            >
              {action?.kind === "REJECT"
                ? `The event “${action.event.title}” will be returned to its organiser with your review comment.`
                : action?.kind === "CANCEL"
                  ? `The published event “${action.event.title}” will be marked cancelled.`
                  : action?.kind === "ARCHIVE"
                    ? `The completed or cancelled event “${action.event.title}” will be archived.`
                    : `The draft “${action?.event.title}” will be permanently deleted.`}
            </AlertDialogDescription>
            {(action?.kind === "REJECT" || action?.kind === "CANCEL") && (
              <div className="space-y-2.5">
                <Label htmlFor="event-action-comment">
                  {action.kind === "REJECT"
                    ? "Review comment *"
                    : "Cancellation reason *"}
                </Label>
                <Textarea
                  id="event-action-comment"
                  value={comment}
                  maxLength={
                    action.kind === "CANCEL"
                      ? EVENT_CANCELLATION_REASON_CHARACTER_LIMIT
                      : 2000
                  }
                  autoFocus={action.kind === "CANCEL"}
                  onChange={(event) => {
                    setComment(event.target.value)
                    setActionError("")
                  }}
                  placeholder={
                    action.kind === "CANCEL"
                      ? "Briefly explain why this event is being cancelled…"
                      : undefined
                  }
                  aria-invalid={Boolean(actionError)}
                  aria-describedby={
                    action.kind === "CANCEL"
                      ? "event-action-comment-help event-action-comment-count"
                      : undefined
                  }
                  rows={action.kind === "CANCEL" ? 4 : 3}
                  className={
                    action.kind === "CANCEL"
                      ? "min-h-28 resize-y bg-background"
                      : "bg-card"
                  }
                />
                {action.kind === "CANCEL" && (
                  <div className="flex items-start justify-between gap-4 text-xs text-muted-foreground">
                    <p id="event-action-comment-help">
                      Enter at least 3 characters to continue.
                    </p>
                    <p
                      id="event-action-comment-count"
                      aria-live="polite"
                      className="shrink-0 tabular-nums"
                    >
                      {countWords(comment).toLocaleString()} /{" "}
                      {EVENT_CANCELLATION_REASON_WORD_LIMIT.toLocaleString()}{" "}
                      words
                    </p>
                  </div>
                )}
              </div>
            )}
            {actionError && (
              <p role="alert" className="text-sm text-destructive">
                {actionError}
              </p>
            )}
            <div className="flex justify-end gap-2">
              <Button
                type="button"
                variant="outline"
                disabled={mutation.isPending}
                onClick={() => setAction(null)}
              >
                Keep event
              </Button>
              <Button
                type="button"
                variant={
                  action?.kind === "DELETE" || action?.kind === "CANCEL"
                    ? "destructive"
                    : "default"
                }
                disabled={mutation.isPending}
                onClick={confirmAction}
              >
                {mutation.isPending && action?.kind === "CANCEL" && (
                  <LoaderCircle
                    className="size-4 animate-spin"
                    aria-hidden="true"
                  />
                )}
                {mutation.isPending
                  ? "Saving…"
                  : action?.kind === "DELETE"
                    ? "Delete draft"
                    : action?.kind === "REJECT"
                      ? "Reject event"
                      : action?.kind === "CANCEL"
                        ? "Cancel event"
                        : "Archive event"}
              </Button>
            </div>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
    </main>
  )
}
