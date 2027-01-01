"use client"

import { BannerPattern } from "@/components/banner-pattern"
import { useRouter } from "next/navigation"
import { showScheduleConflict } from "@/features/events/lib/event-form-errors"
import {
  BulkSelectionCell,
  BulkSelectionHead,
  CatalogBulkActions,
  CatalogBulkProvider,
  type BulkAction,
} from "@/features/catalog-management/components/catalog-bulk-actions"

import { SearchField } from "@/components/search-field"
import { StatusBadge } from "@/components/ui/status-badge"

import { useEffect, useState } from "react"
import Link from "next/link"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import {
  EyeOff,
  Send,
  CalendarDays,
  ChevronDown,
  CalendarX2,
  Check,
  CircleX,
  Clock3,
  DoorClosed,
  DoorOpen,
  EllipsisVertical,
  Eye,
  LoaderCircle,
  Lock,
  Pencil,
  Plus,
  Trash2,
  UsersRound,
  X,
} from "lucide-react"
import { toast } from "sonner"

import { ListEmptyState } from "@/components/empty-state"
import { FilterBar } from "@/features/management/components/workflow-ui"
import { PageTitle } from "@/components/page-title"
import {
  AlertDialog,
  AlertDialogBackdrop,
  AlertDialogDescription,
  AlertDialogPopup,
  AlertDialogPortal,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuCheckboxItem,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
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
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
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
  submitEvent,
  unpublishEvent,
  closeEventRegistration,
  reopenEventRegistration,
  cancelEvent,
  deleteEvent,
  eventKeys,
  reviewEvent,
  type EventApprovalStatus,
  type EventFilters,
  type EventListScope,
  type EventParticipationFormat,
  type EventRecord,
  type EventStatus,
} from "@/features/events/api/events-api"
import {
  useEventOptions,
  useEvents,
  useEventSummary,
  useEventSubmissionPolicy,
} from "@/features/events/hooks/use-events"
import { canReviewEvent } from "@/features/events/lib/event-review"
import { formatEventDate } from "@/features/events/lib/event-time"

type DialogAction = {
  kind:
    | "APPROVE"
    | "REJECT"
    | "CANCEL"
    | "PUBLISH"
    | "UNPUBLISH"
    | "CLOSE_REGISTRATION"
    | "REOPEN_REGISTRATION"
    | "ARCHIVE"
    | "DELETE"
  event: EventRecord
} | null

type EventListFilterValues = {
  status: EventStatus | "ALL"
  approvalStatus: EventApprovalStatus | "ALL"
  eventTypeIds: string[]
  focusAreaIds: string[]
  sdgIds: string[]
  gnhPillarIds: string[]
  participationFormat: EventParticipationFormat | "ALL"
  startAtFrom: string
  startAtTo: string
}

type CatalogFilterKey =
  "eventTypeIds" | "focusAreaIds" | "sdgIds" | "gnhPillarIds"
function createEmptyEventListFilters(): EventListFilterValues {
  return {
    status: "ALL",
    approvalStatus: "ALL",
    eventTypeIds: [],
    focusAreaIds: [],
    sdgIds: [],
    gnhPillarIds: [],
    participationFormat: "ALL",
    startAtFrom: "",
    startAtTo: "",
  }
}

function localDateTimeToIso(value: string) {
  return value ? new Date(value).toISOString() : undefined
}

const EVENT_CANCELLATION_REASON_WORD_LIMIT = 400
const EVENT_CANCELLATION_REASON_CHARACTER_LIMIT = 25_000

function statusLabel(status: EventStatus) {
  return status === "PENDING_APPROVAL"
    ? "Awaiting review"
    : status === "OPEN"
      ? "Open"
      : status === "ARCHIVED"
        ? "Finalized"
        : status.charAt(0) + status.slice(1).toLowerCase().replaceAll("_", " ")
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
  const router = useRouter()
  const access = usePermissions()
  const currentUser = useCurrentUser()
  const queryClient = useQueryClient()
  const submissionPolicy = useEventSubmissionPolicy(
    currentUser.data?.id,
    access.can("events.publish")
  )
  const needsApproval =
    submissionPolicy.data?.submission_mode === "APPROVAL_REQUIRED"
  const publishLabel = needsApproval ? "Submit for approval" : "Publish event"
  const [clientNow, setClientNow] = useState<number>()
  useEffect(() => {
    const timer = window.setTimeout(() => setClientNow(Date.now()), 0)
    return () => window.clearTimeout(timer)
  }, [])
  const [search, setSearch] = useState("")
  const [appliedFilters, setAppliedFilters] = useState<EventListFilterValues>(
    createEmptyEventListFilters
  )
  const [draftFilters, setDraftFilters] = useState<EventListFilterValues>(
    createEmptyEventListFilters
  )
  const [filterError, setFilterError] = useState("")
  // People who can see events beyond their own start on the ones they manage.
  const canSeeOtherEvents = access.can(
    ["events.manage_all", "events.approve"],
    "any"
  )
  const [scopeChoice, setScopeChoice] = useState<EventListScope>("mine")
  const scope: EventListScope = canSeeOtherEvents ? scopeChoice : "all"
  const [page, setPage] = useState(1)
  const [action, setAction] = useState<DialogAction>(null)
  const [comment, setComment] = useState("")
  const [actionError, setActionError] = useState("")
  const eventOptions = useEventOptions()
  const filters: EventFilters = {
    page,
    page_size: 20,
    search,
    status: appliedFilters.status,
    approval_status: appliedFilters.approvalStatus,
    event_type_ids: appliedFilters.eventTypeIds,
    focus_area_ids: appliedFilters.focusAreaIds,
    sdg_ids: appliedFilters.sdgIds,
    gnh_pillar_ids: appliedFilters.gnhPillarIds,
    participation_format: appliedFilters.participationFormat,
    start_at_from: localDateTimeToIso(appliedFilters.startAtFrom),
    start_at_to: localDateTimeToIso(appliedFilters.startAtTo),
    sort_by: "created_at" as const,
    sort_order: "desc" as const,
    scope,
  }
  const eventsQuery = useEvents(filters)
  const summaryQuery = useEventSummary(scope)
  const mutation = useMutation({
    mutationFn: async ({ kind, event }: Exclude<DialogAction, null>) => {
      if (kind === "APPROVE" || kind === "REJECT")
        return reviewEvent(event.id, {
          decision: kind,
          comment: comment.trim(),
        })
      if (kind === "CANCEL") return cancelEvent(event.id, comment.trim())
      if (kind === "PUBLISH") return submitEvent(event.id)
      if (kind === "UNPUBLISH") return unpublishEvent(event.id)
      if (kind === "CLOSE_REGISTRATION") return closeEventRegistration(event.id)
      if (kind === "REOPEN_REGISTRATION")
        return reopenEventRegistration(event.id)
      if (kind === "ARCHIVE") return archiveEvent(event.id)
      await deleteEvent(event.id)
      return event
    },
    onSuccess: async (_result, variables) => {
      setAction(null)
      setComment("")
      setActionError("")
      const messages = {
        APPROVE: "Event approved and opened to its selected audience.",
        REJECT: "Event rejected.",
        CANCEL: "Event cancelled.",
        PUBLISH:
          _result.status === "PENDING_APPROVAL"
            ? "Event submitted for approval."
            : "Event published.",
        UNPUBLISH: "Event moved to drafts.",
        CLOSE_REGISTRATION: "Registration closed.",
        REOPEN_REGISTRATION: "Registration reopened.",
        ARCHIVE: "Event records finalized.",
        DELETE: "Event deleted.",
      }
      toast.success(messages[variables.kind])
      if (variables.kind === "ARCHIVE") {
        void queryClient.invalidateQueries({ queryKey: ["service-hours"] })
      }
      if (variables.kind === "DELETE" && records.length === 1 && page > 1)
        setPage(page - 1)
      await queryClient.invalidateQueries({ queryKey: eventKeys.all })
    },
    onError: (error, variables) => {
      showScheduleConflict(error, router.push)
      const message =
        error instanceof Error
          ? error.message
          : "Could not complete the event action."
      // Reopening runs without a dialog, so its error needs a toast.
      if (variables.kind === "REOPEN_REGISTRATION") toast.error(message)
      else setActionError(message)
    },
  })
  const records = eventsQuery.data?.data ?? []
  const totalPages = Math.max(1, eventsQuery.data?.meta.total_pages ?? 1)
  if (
    eventsQuery.isSuccess &&
    !eventsQuery.isPlaceholderData &&
    page > totalPages
  )
    setPage(totalPages)
  const activeFilterCount = [
    appliedFilters.status !== "ALL",
    appliedFilters.approvalStatus !== "ALL",
    appliedFilters.eventTypeIds.length > 0,
    appliedFilters.focusAreaIds.length > 0,
    appliedFilters.sdgIds.length > 0,
    appliedFilters.gnhPillarIds.length > 0,
    appliedFilters.participationFormat !== "ALL",
    Boolean(appliedFilters.startAtFrom || appliedFilters.startAtTo),
  ].filter(Boolean).length
  const hasActiveFilters = Boolean(
    search.trim() || activeFilterCount > 0 || page > 1
  )
  const showEmptyStateCreateAction =
    eventsQuery.isSuccess && records.length === 0 && !hasActiveFilters
  const showingOnlyMine = canSeeOtherEvents && scope === "mine"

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
    if (action.kind === "APPROVE" && comment.trim().length < 3) {
      setActionError("Enter an approval note of at least 3 characters.")
      return
    }
    mutation.mutate(action)
  }

  function updateFilters(next: EventListFilterValues) {
    setDraftFilters(next)
    if (
      next.startAtFrom &&
      next.startAtTo &&
      new Date(next.startAtFrom).getTime() > new Date(next.startAtTo).getTime()
    ) {
      setFilterError(
        "The end date and time must be after the start date and time."
      )
      return
    }
    setFilterError("")
    setAppliedFilters(next)
    setPage(1)
  }

  function clearAllFilters() {
    setSearch("")
    setAppliedFilters(createEmptyEventListFilters())
    setDraftFilters(createEmptyEventListFilters())
    setFilterError("")
    setPage(1)
  }

  function toggleCatalogSelection(key: CatalogFilterKey, id: string) {
    updateFilters({
      ...draftFilters,
      [key]: draftFilters[key].includes(id)
        ? draftFilters[key].filter((selectedId) => selectedId !== id)
        : [...draftFilters[key], id],
    })
  }

  const eventTypes = eventOptions.data?.eventTypes ?? []
  const focusAreas = eventOptions.data?.focusAreas ?? []
  const sdgs = eventOptions.data?.sdgs ?? []
  const gnhPillars = eventOptions.data?.gnhPillars ?? []

  const canManageEvent = (event: EventRecord) =>
    currentUser.data?.id === event.created_by_user_id ||
    (event.status !== "REJECTED" && access.can("events.manage_all"))
  // Finalizing (stored as ARCHIVED) locks attendance and service hours. Cancelled
  // events are already locked, so only completed events offer it.
  const canFinalizeEvent = (event: EventRecord) =>
    canManageEvent(event) &&
    event.status === "COMPLETED" &&
    event.attendance_review_count === 0
  const canUnpublishEvent = (event: EventRecord) =>
    canManageEvent(event) &&
    event.status === "OPEN" &&
    Boolean(
      event.published_at &&
      event.start_at &&
      clientNow !== undefined &&
      Date.parse(event.start_at) > clientNow
    ) &&
    event.has_protected_history === false &&
    !event.change_request_pending
  // Closing registration early only narrows access, so it needs no approval.
  // Reopening restores the deadline that was in force before it closed.
  const canChangeRegistration = (event: EventRecord) =>
    (canManageEvent(event) || Boolean(event.can_co_manage)) &&
    access.can("events.update") &&
    (event.status === "OPEN" || event.status === "FULL") &&
    !event.change_request_pending &&
    Boolean(
      event.published_at &&
      event.start_at &&
      clientNow !== undefined &&
      Date.parse(event.start_at) > clientNow
    )
  const canCloseRegistration = (event: EventRecord) =>
    canChangeRegistration(event) &&
    Boolean(
      event.registration_closes_at &&
      clientNow !== undefined &&
      Date.parse(event.registration_closes_at) > clientNow
    )
  const canReopenRegistration = (event: EventRecord) =>
    canChangeRegistration(event) &&
    Boolean(
      event.registration_scheduled_closes_at &&
      event.start_at &&
      clientNow !== undefined &&
      Date.parse(event.registration_scheduled_closes_at) > clientNow &&
      Date.parse(event.registration_scheduled_closes_at) <=
        Date.parse(event.start_at)
    )
  const canDeleteEvent = (event: EventRecord) =>
    canManageEvent(event) &&
    event.has_protected_history === false &&
    event.status !== "PENDING_APPROVAL" &&
    event.status !== "ARCHIVED" &&
    (!event.change_request_pending || event.status === "CANCELLED")
  const byId = new Map(records.map((event) => [event.id, event]))
  const eligible = (check: (event: EventRecord) => boolean) => (id: string) => {
    const event = byId.get(id)
    return Boolean(event && check(event))
  }
  const operations: BulkAction[] = []
  if (access.can("events.archive"))
    operations.push({
      id: "finalize",
      label: "Finalize",
      completed: "finalized",
      description:
        "Attendance and service hours for these completed events will be locked. Reports and certificates stay available.",
      eligible: eligible(canFinalizeEvent),
      run: archiveEvent,
      icon: Lock,
    })
  if (access.can("events.publish"))
    operations.push({
      id: "unpublish",
      label: "Unpublish",
      completed: "moved to drafts",
      description:
        "These upcoming events move to Draft and leave volunteer opportunities.",
      eligible: eligible(canUnpublishEvent),
      run: unpublishEvent,
      icon: EyeOff,
    })
  if (access.can("events.delete"))
    operations.push({
      id: "delete-draft",
      label: "Delete",
      completed: "deleted",
      destructive: true,
      description:
        "This permanently removes the selected drafts or rejected events.",
      eligible: eligible(
        (event) =>
          (event.status === "DRAFT" || event.status === "REJECTED") &&
          canDeleteEvent(event)
      ),
      run: (id) => deleteEvent(id, true),
      icon: Trash2,
    })
  const content = (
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

      {canSeeOtherEvents && (
        <Tabs
          value={scope}
          onValueChange={(value) => {
            setScopeChoice(value as EventListScope)
            setPage(1)
          }}
          className="mb-4"
        >
          <TabsList aria-label="Events to show">
            <TabsTrigger value="mine">My events</TabsTrigger>
            <TabsTrigger value="all">All events</TabsTrigger>
          </TabsList>
        </Tabs>
      )}

      <section aria-label="Event counts" className="mb-6">
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4 2xl:grid-cols-7">
          {[
            {
              label:
                access.can("events.manage_all") && scope === "all"
                  ? "All events"
                  : "My events",
              value: summaryQuery.data?.total,
              icon: CalendarDays,
            },
            {
              label: "Completed",
              value: summaryQuery.data?.completed,
              icon: Check,
            },
            {
              label: "Cancelled",
              value: summaryQuery.data?.cancelled,
              icon: X,
            },
            {
              label: "Awaiting review",
              value: summaryQuery.data?.awaiting_approval,
              icon: Clock3,
            },
            {
              label: "Attendance records to review",
              value: summaryQuery.data?.attendance_to_review,
              icon: UsersRound,
            },
            {
              label: "Open",
              value: summaryQuery.data?.open,
              icon: UsersRound,
            },
            {
              label: "Full",
              value: summaryQuery.data?.full,
              icon: UsersRound,
            },
          ].map(({ label, value, icon: Icon }) => (
            <Card
              key={label}
              className="relative gap-2 border border-border bg-card p-3 shadow-none ring-0"
            >
              <BannerPattern variant="part" />
              <CardHeader className="relative flex flex-row items-start gap-2 p-0">
                <Icon
                  aria-hidden="true"
                  className="mt-0.5 size-4 shrink-0 text-muted-foreground"
                />
                <CardTitle className="text-sm font-normal text-muted-foreground">
                  {label}
                </CardTitle>
              </CardHeader>
              <CardContent className="relative mt-auto p-0">
                {summaryQuery.isPending ? (
                  <Skeleton className="mt-1 h-6 w-10" />
                ) : (
                  <p className="mt-1 text-xl font-semibold tabular-nums">
                    {value ?? "?"}
                  </p>
                )}
              </CardContent>
            </Card>
          ))}
        </div>
      </section>

      <FilterBar
        secondaryActions={operations.length > 0 && <CatalogBulkActions />}
        activeCount={activeFilterCount + (search.trim() ? 1 : 0)}
        onClear={clearAllFilters}
        onRefresh={() => {
          if (!filterError) void eventsQuery.refetch()
        }}
        refreshing={eventsQuery.isFetching || Boolean(filterError)}
        action={
          access.can("events.create") && !showEmptyStateCreateAction ? (
            <Button
              nativeButton={false}
              render={<Link href="/dashboard/events/new" />}
            >
              <Plus /> Add events
            </Button>
          ) : undefined
        }
        advanced={
          <>
            {[
              {
                key: "eventTypeIds" as const,
                label: "Event type",
                items: eventTypes,
              },
              {
                key: "focusAreaIds" as const,
                label: "Focus area",
                items: focusAreas,
              },
              {
                key: "sdgIds" as const,
                label: "Sustainable Development Goals",
                items: sdgs,
              },
              {
                key: "gnhPillarIds" as const,
                label: "GNH pillars",
                items: gnhPillars,
              },
            ].map(({ key, label, items }) => (
              <div key={key} className="min-w-0 space-y-2">
                <Label>{label}</Label>
                <DropdownMenu>
                  <DropdownMenuTrigger
                    render={
                      <Button
                        type="button"
                        variant="outline"
                        className="w-full min-w-0 justify-between font-normal"
                        disabled={
                          eventOptions.isPending || eventOptions.isError
                        }
                        aria-label={label}
                      />
                    }
                  >
                    <span className="truncate">
                      {draftFilters[key].length
                        ? items
                            .filter((item) =>
                              draftFilters[key].includes(item.id)
                            )
                            .map((item) => item.name)
                            .join(", ") ||
                          `${draftFilters[key].length} selected`
                        : `All ${label.toLowerCase()}`}
                    </span>
                    <ChevronDown />
                  </DropdownMenuTrigger>
                  <DropdownMenuContent
                    align="start"
                    className="max-h-72 max-w-[calc(100vw-2rem)] min-w-48 overflow-y-auto"
                  >
                    {items.map((item) => (
                      <DropdownMenuCheckboxItem
                        key={item.id}
                        checked={draftFilters[key].includes(item.id)}
                        onCheckedChange={() =>
                          toggleCatalogSelection(key, item.id)
                        }
                      >
                        {item.name}
                      </DropdownMenuCheckboxItem>
                    ))}
                    {!items.length && (
                      <p className="p-2 text-sm text-muted-foreground">
                        No options available.
                      </p>
                    )}
                  </DropdownMenuContent>
                </DropdownMenu>
              </div>
            ))}
            {eventOptions.isError && (
              <p role="alert" className="text-sm text-destructive">
                Could not load filter options.{" "}
                <Button
                  variant="link"
                  onClick={() => void eventOptions.refetch()}
                >
                  Try again
                </Button>
              </p>
            )}
            {[
              {
                key: "status" as const,
                label: "Event status",
                options: [
                  ["ALL", "Status"],
                  ["DRAFT", "Draft"],
                  ["PENDING_APPROVAL", "Awaiting review"],
                  ["OPEN", "Open"],
                  ["FULL", "Full"],
                  ["COMPLETED", "Completed"],
                  ["CANCELLED", "Cancelled"],
                  ["REJECTED", "Rejected"],
                  ["ARCHIVED", "Finalized"],
                ],
              },
              {
                key: "approvalStatus" as const,
                label: "Approval outcome",
                options: [
                  ["ALL", "All outcomes"],
                  ["PENDING", "Awaiting review"],
                  ["APPROVED", "Approved"],
                  ["REJECTED", "Rejected"],
                  ["NOT_SUBMITTED", "No approval record"],
                ],
              },
              {
                key: "participationFormat" as const,
                label: "Participation format",
                options: [
                  ["ALL", "All formats"],
                  ["IN_PERSON", "In person"],
                  ["VIRTUAL", "Virtual"],
                  ["HYBRID", "Hybrid"],
                ],
              },
            ].map(({ key, label, options }) => (
              <div key={key} className="min-w-0 space-y-2">
                <Label htmlFor={`event-filter-${key}`}>{label}</Label>
                <Select
                  value={draftFilters[key]}
                  items={options.map(([value, label]) => ({ value, label }))}
                  onValueChange={(value) =>
                    updateFilters({ ...draftFilters, [key]: value ?? "ALL" })
                  }
                >
                  <SelectTrigger
                    id={`event-filter-${key}`}
                    className="w-full bg-card"
                  >
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {options.map(([value, label]) => (
                      <SelectItem key={value} value={value}>
                        {label}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            ))}
            {(
              [
                ["startAtFrom", "Start date and time from"],
                ["startAtTo", "Start date and time to"],
              ] as const
            ).map(([key, label]) => (
              <div key={key} className="min-w-0 space-y-2">
                <Label htmlFor={`event-filter-${key}`}>{label}</Label>
                <Input
                  id={`event-filter-${key}`}
                  type="datetime-local"
                  value={draftFilters[key]}
                  onChange={(event) =>
                    updateFilters({
                      ...draftFilters,
                      [key]: event.target.value,
                    })
                  }
                />
              </div>
            ))}
            {filterError && (
              <p role="alert" className="text-sm text-destructive">
                {filterError}
              </p>
            )}
          </>
        }
        primaryControl={
          <SearchField
            label="Search events"
            value={search}
            onChange={(next) => {
              setSearch(next)
              setPage(1)
            }}
          />
        }
      />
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
        <div className="space-y-3 rounded-lg border bg-card p-5">
          {Array.from({ length: 7 }, (_, index) => (
            <Skeleton key={index} className="h-9 w-full" />
          ))}
        </div>
      ) : eventsQuery.data.data.length === 0 ? (
        <ListEmptyState
          icon={CalendarDays}
          title={showingOnlyMine ? "No events of yours yet" : "No events yet"}
          description={
            showingOnlyMine
              ? "Events you create or co-manage appear here. Other events are under All events."
              : "Events will appear here once they have been created."
          }
          filtered={hasActiveFilters}
          onReset={clearAllFilters}
          createAction={
            showEmptyStateCreateAction &&
            (access.can("events.create") || showingOnlyMine) && (
              <div className="flex flex-wrap justify-center gap-2">
                {access.can("events.create") && (
                  <Button
                    nativeButton={false}
                    render={<Link href="/dashboard/events/new" />}
                    className="gap-2"
                  >
                    <Plus className="size-4" />
                    Add events
                  </Button>
                )}
                {showingOnlyMine && (
                  <Button
                    variant="outline"
                    onClick={() => {
                      setScopeChoice("all")
                      setPage(1)
                    }}
                  >
                    Show all events
                  </Button>
                )}
              </div>
            )
          }
        />
      ) : (
        <TableFrame>
          <Table responsive className="min-w-[1050px]">
            <TableHeader>
              <TableRow className="bg-muted/50">
                <BulkSelectionHead />
                <TableHead>Event</TableHead>
                <TableHead>Event type</TableHead>
                <TableHead>Date & time</TableHead>
                <TableHead>Location</TableHead>
                <TableHead>Volunteers</TableHead>
                <TableHead>Participated</TableHead>
                <TableHead>Hour</TableHead>
                <TableHead>Event status</TableHead>
                <TableHead className="w-12 text-right">Action</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {records.map((event) => {
                const canManage = canManageEvent(event)
                const draft =
                  event.status === "DRAFT" || event.status === "REJECTED"
                const published =
                  event.status === "OPEN" || event.status === "FULL"
                const upcoming =
                  published &&
                  event.start_at !== null &&
                  clientNow !== undefined &&
                  Date.parse(event.start_at) > clientNow
                const canEdit =
                  (canManage || (event.can_co_manage && published)) &&
                  access.can("events.update") &&
                  (draft || (upcoming && !event.change_request_pending))
                const canPublish =
                  canManage &&
                  draft &&
                  access.can("events.publish") &&
                  submissionPolicy.isSuccess
                const canUnpublish =
                  access.can("events.publish") && canUnpublishEvent(event)
                const canFinalize =
                  access.can("events.archive") && canFinalizeEvent(event)
                const canDelete =
                  access.can("events.delete") && canDeleteEvent(event)
                const canReview =
                  event.status === "PENDING_APPROVAL" &&
                  canReviewEvent(event, currentUser.data?.id, access.can)
                const canCancel =
                  canManage &&
                  (published || event.status === "PENDING_APPROVAL") &&
                  access.can("events.cancel")
                return (
                  <TableRow key={event.id}>
                    <BulkSelectionCell id={event.id} name={event.title} />
                    <TableCell
                      mobile="title"
                      className="w-[250px] max-w-[250px] overflow-hidden"
                    >
                      <Link
                        href={
                          draft && canEdit
                            ? `/dashboard/events/${event.id}/edit`
                            : `/dashboard/events/${event.id}`
                        }
                        title={event.title}
                        className="block truncate font-medium hover:text-primary-text"
                      >
                        {event.title}
                      </Link>
                    </TableCell>
                    <TableCell mobileLabel="Event type">
                      {event.event_type_name}
                    </TableCell>
                    <TableCell
                      mobileLabel="Date & time"
                      className="whitespace-nowrap"
                    >
                      {formatEventDate(event.start_at, event.timezone_name)}
                    </TableCell>
                    <TableCell
                      mobile="wide"
                      mobileLabel="Location"
                      className="max-w-[180px]"
                    >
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
                    <TableCell mobileLabel="Volunteers">
                      {access.can("registrations.read") ? (
                        <Link
                          className="hover:text-primary-text"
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
                    <TableCell mobileLabel="Participated">
                      {event.participated_count}
                    </TableCell>
                    <TableCell mobileLabel="Hours">
                      {event.service_hours !== null
                        ? `${Number(event.service_hours).toLocaleString()} hrs`
                        : "Not set"}
                    </TableCell>
                    <TableCell mobile="status">
                      <StatusBadge>{eventDisplayStatus(event)}</StatusBadge>
                    </TableCell>

                    <TableCell mobile="action" className="text-right">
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
                        <DropdownMenuContent align="end" className="min-w-44">
                          {canEdit && (
                            <DropdownMenuItem
                              render={
                                <Link
                                  href={`/dashboard/events/${event.id}/edit`}
                                />
                              }
                            >
                              <Pencil className="size-4" aria-hidden="true" />
                              Edit event
                            </DropdownMenuItem>
                          )}
                          {canPublish && (
                            <DropdownMenuItem
                              onClick={() => openAction("PUBLISH", event)}
                            >
                              <Send className="size-4" aria-hidden="true" />
                              {publishLabel}
                            </DropdownMenuItem>
                          )}
                          {canUnpublish && (
                            <DropdownMenuItem
                              onClick={() => openAction("UNPUBLISH", event)}
                            >
                              <EyeOff className="size-4" aria-hidden="true" />
                              Unpublish event
                            </DropdownMenuItem>
                          )}
                          {canCloseRegistration(event) && (
                            <DropdownMenuItem
                              onClick={() =>
                                openAction("CLOSE_REGISTRATION", event)
                              }
                            >
                              <DoorClosed
                                className="size-4"
                                aria-hidden="true"
                              />
                              Close registration
                            </DropdownMenuItem>
                          )}
                          {canReopenRegistration(event) && (
                            <DropdownMenuItem
                              disabled={mutation.isPending}
                              onClick={() =>
                                mutation.mutate({
                                  kind: "REOPEN_REGISTRATION",
                                  event,
                                })
                              }
                            >
                              <DoorOpen className="size-4" aria-hidden="true" />
                              Reopen registration
                            </DropdownMenuItem>
                          )}
                          {canFinalize && (
                            <DropdownMenuItem
                              onClick={() => openAction("ARCHIVE", event)}
                            >
                              <Lock className="size-4" aria-hidden="true" />
                              Finalize records
                            </DropdownMenuItem>
                          )}
                          {canReview && (
                            <>
                              <DropdownMenuItem
                                onClick={() => openAction("APPROVE", event)}
                              >
                                <Check className="size-4" aria-hidden="true" />
                                Approve event
                              </DropdownMenuItem>
                              <DropdownMenuItem
                                onClick={() => openAction("REJECT", event)}
                              >
                                <CircleX
                                  className="size-4"
                                  aria-hidden="true"
                                />
                                Reject event
                              </DropdownMenuItem>
                            </>
                          )}
                          {canCancel && (
                            <DropdownMenuItem
                              onClick={() => openAction("CANCEL", event)}
                            >
                              <CalendarX2
                                className="size-4"
                                aria-hidden="true"
                              />
                              Cancel event
                            </DropdownMenuItem>
                          )}
                          <DropdownMenuItem
                            render={
                              <Link href={`/dashboard/events/${event.id}`} />
                            }
                          >
                            <Eye className="size-4" aria-hidden="true" />
                            View details
                          </DropdownMenuItem>
                          {canDelete && (
                            <>
                              <DropdownMenuSeparator />
                              <DropdownMenuItem
                                variant="destructive"
                                onClick={() => openAction("DELETE", event)}
                              >
                                <Trash2 className="size-4" aria-hidden="true" />
                                Delete event
                              </DropdownMenuItem>
                            </>
                          )}
                        </DropdownMenuContent>
                      </DropdownMenu>
                    </TableCell>
                  </TableRow>
                )
              })}
            </TableBody>
          </Table>

          <DataTablePagination
            page={Math.min(page, totalPages)}
            pageSize={eventsQuery.data.meta.page_size}
            totalItems={eventsQuery.data.meta.total_items}
            onPageChange={setPage}
          />
        </TableFrame>
      )}
      <AlertDialog
        open={Boolean(action)}
        onOpenChange={(open) => {
          if (!open && !mutation.isPending) setAction(null)
        }}
      >
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>
              {action?.kind === "APPROVE"
                ? "Approve this event?"
                : action?.kind === "REJECT"
                  ? "Reject this event?"
                  : action?.kind === "CANCEL"
                    ? "Cancel this event?"
                    : action?.kind === "UNPUBLISH"
                      ? "Unpublish this event?"
                      : action?.kind === "CLOSE_REGISTRATION"
                        ? "Close registration now?"
                        : action?.kind === "PUBLISH"
                          ? `${publishLabel}?`
                          : action?.kind === "ARCHIVE"
                            ? "Finalize event records?"
                            : "Delete this event?"}
            </AlertDialogTitle>
            <AlertDialogDescription>
              {action?.kind === "APPROVE"
                ? `The event “${action.event.title}” will be approved and opened to its selected audience. Add a short note for the organiser.`
                : action?.kind === "REJECT"
                  ? `The event “${action.event.title}” will be returned to its organiser with your review comment.`
                  : action?.kind === "CANCEL"
                    ? `The published event “${action.event.title}” will be marked cancelled.`
                    : action?.kind === "UNPUBLISH"
                      ? `"${action.event.title}" will move to Draft and disappear from volunteer opportunities until it is published again.`
                      : action?.kind === "CLOSE_REGISTRATION"
                        ? `Volunteers can no longer register for "${action.event.title}". Everyone already registered keeps their place, and the waitlist stays. You can reopen registration until the original deadline.`
                        : action?.kind === "PUBLISH"
                          ? needsApproval
                            ? `"${action.event.title}" will become visible to its audience after approval.`
                            : `"${action.event.title}" will become visible to its selected audience.`
                          : action?.kind === "ARCHIVE"
                            ? `Attendance and service hours for "${action.event.title}" will be locked and can't be changed afterwards. You can still submit the event report and issue certificates.`
                            : `"${action?.event.title}" will be permanently deleted.`}
            </AlertDialogDescription>
            {(action?.kind === "APPROVE" ||
              action?.kind === "REJECT" ||
              action?.kind === "CANCEL") && (
              <div className="space-y-2.5">
                <Label htmlFor="event-action-comment">
                  {action.kind === "APPROVE"
                    ? "Approval note *"
                    : action.kind === "REJECT"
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
                      : action.kind === "APPROVE"
                        ? "Add a short note for the organiser…"
                        : undefined
                  }
                  aria-invalid={Boolean(actionError)}
                  aria-describedby={
                    action.kind === "CANCEL"
                      ? "event-action-comment-help event-action-comment-count"
                      : undefined
                  }
                  rows={3}
                  className="bg-card"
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
                    ? "Delete event"
                    : action?.kind === "APPROVE"
                      ? "Approve event"
                      : action?.kind === "REJECT"
                        ? "Reject event"
                        : action?.kind === "CANCEL"
                          ? "Cancel event"
                          : action?.kind === "UNPUBLISH"
                            ? "Unpublish event"
                            : action?.kind === "CLOSE_REGISTRATION"
                              ? "Close registration"
                              : action?.kind === "ARCHIVE"
                                ? "Finalize records"
                                : publishLabel}
              </Button>
            </div>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
    </main>
  )
  return (
    <CatalogBulkProvider
      records={records.map(({ id, title }) => ({ id, name: title }))}
      scope={JSON.stringify(filters)}
      operations={operations}
      disabled={
        Boolean(action) || mutation.isPending || eventsQuery.isPlaceholderData
      }
      onComplete={() => {
        void queryClient.invalidateQueries({ queryKey: ["service-hours"] })
        return queryClient.invalidateQueries({ queryKey: eventKeys.all })
      }}
    >
      {content}
    </CatalogBulkProvider>
  )
}
