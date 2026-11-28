"use client"

import { StatusBadge } from "@/components/ui/status-badge"

import { useEffect, useState } from "react"
import Link from "next/link"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import {
  EyeOff,
  Send,
  CalendarDays,
  CalendarX2,
  Check,
  CircleCheck,
  CircleX,
  Clock3,
  EllipsisVertical,
  Eye,
  Filter,
  LoaderCircle,
  MapPin,
  Pencil,
  Plus,
  Search,
  Trash2,
  Target,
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
import { Button } from "@/components/ui/button"
import { Calendar } from "@/components/ui/calendar"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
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
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { countWords, richTextToPlainText } from "@/lib/description"
import {
  submitEvent,
  unpublishEvent,
  cancelEvent,
  deleteEvent,
  eventKeys,
  reviewEvent,
  type EventApprovalStatus,
  type EventCatalogItem,
  type EventFilters,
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
import { formatEventDate } from "@/features/events/lib/event-time"

type DialogAction = {
  kind: "APPROVE" | "REJECT" | "CANCEL" | "PUBLISH" | "UNPUBLISH" | "DELETE"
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

function filterDatePart(value: string) {
  return value.slice(0, 10)
}

function filterTimePart(value: string, fallback: string) {
  return value.slice(11, 16) || fallback
}

const EVENT_CANCELLATION_REASON_WORD_LIMIT = 400
const EVENT_CANCELLATION_REASON_CHARACTER_LIMIT = 25_000

function statusLabel(status: EventStatus) {
  return status === "PENDING_APPROVAL"
    ? "Awaiting review"
    : status === "OPEN"
      ? "Open"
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
  const [filtersOpen, setFiltersOpen] = useState(false)
  const [filterTab, setFilterTab] = useState("event-type")
  const [catalogSearch, setCatalogSearch] = useState("")
  const [filterError, setFilterError] = useState("")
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
    sort_by: "start_at" as const,
    sort_order: "asc" as const,
  }
  const eventsQuery = useEvents(filters)
  const summaryQuery = useEventSummary()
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
        DELETE: "Event deleted.",
      }
      toast.success(messages[variables.kind])
      if (variables.kind === "DELETE" && records.length === 1 && page > 1)
        setPage(page - 1)
      await queryClient.invalidateQueries({ queryKey: eventKeys.all })
    },
    onError: (error) =>
      setActionError(
        error instanceof Error
          ? error.message
          : "Could not complete the event action."
      ),
  })
  const records = eventsQuery.data?.data ?? []
  const totalPages = Math.max(1, eventsQuery.data?.meta.total_pages ?? 1)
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

  function openFilters() {
    setDraftFilters({
      ...appliedFilters,
      eventTypeIds: [...appliedFilters.eventTypeIds],
      focusAreaIds: [...appliedFilters.focusAreaIds],
      sdgIds: [...appliedFilters.sdgIds],
      gnhPillarIds: [...appliedFilters.gnhPillarIds],
    })
    setFilterError("")
    setFiltersOpen(true)
  }

  function applyFilters() {
    const startAtFrom = draftFilters.startAtFrom
      ? new Date(draftFilters.startAtFrom).getTime()
      : null
    const startAtTo = draftFilters.startAtTo
      ? new Date(draftFilters.startAtTo).getTime()
      : null
    if (startAtFrom !== null && startAtTo !== null && startAtFrom > startAtTo) {
      setFilterError(
        "The end date and time must be after the start date and time."
      )
      return
    }
    setAppliedFilters(draftFilters)
    setFiltersOpen(false)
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
    setDraftFilters((current) => ({
      ...current,
      [key]: current[key].includes(id)
        ? current[key].filter((selectedId) => selectedId !== id)
        : [...current[key], id],
    }))
  }

  function visibleCatalogItems(items: EventCatalogItem[]) {
    const query = catalogSearch.trim().toLocaleLowerCase()
    return query
      ? items.filter((item) => item.name.toLocaleLowerCase().includes(query))
      : items
  }

  const eventTypes = eventOptions.data?.eventTypes ?? []
  const focusAreas = eventOptions.data?.focusAreas ?? []
  const sdgs = eventOptions.data?.sdgs ?? []
  const gnhPillars = eventOptions.data?.gnhPillars ?? []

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

      <section aria-label="Event counts" className="mb-6">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 2xl:grid-cols-7">
          {[
            {
              label: access.can("events.manage_all")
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
              className="gap-2 border border-border bg-card p-3 shadow-none ring-0"
            >
              <CardHeader className="flex flex-row items-center justify-between gap-2 p-0">
                <CardTitle className="text-sm font-normal text-muted-foreground">
                  {label}
                </CardTitle>
                <Icon
                  aria-hidden="true"
                  className="size-4 shrink-0 text-muted-foreground"
                />
              </CardHeader>
              <CardContent className="p-0">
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

      <ListToolbar
        className="mb-4"
        actions={
          access.can("events.create") &&
          !showEmptyStateCreateAction && (
            <Button
              nativeButton={false}
              render={<Link href="/dashboard/events/new" />}
              className="gap-2"
            >
              <Plus className="size-4" />
              Add events
            </Button>
          )
        }
      >
        <div className="relative w-full sm:w-[420px] lg:w-[460px]">
          <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            value={search}
            onChange={(event) => {
              setSearch(event.target.value)
              setPage(1)
            }}
            placeholder="Search event, type, location or organiser"
            aria-label="Search events"
            className="bg-card pl-9"
          />
        </div>
        <Button
          type="button"
          variant="outline"
          onClick={openFilters}
          className="w-full sm:w-auto"
        >
          <Filter className="size-4" aria-hidden="true" />
          Filter
          {activeFilterCount > 0 && (
            <span className="ml-1 inline-flex size-5 items-center justify-center rounded-full bg-primary text-xs text-primary-foreground">
              {activeFilterCount}
            </span>
          )}
        </Button>
        {hasActiveFilters && (
          <Button type="button" variant="ghost" onClick={clearAllFilters}>
            Clear filters
          </Button>
        )}
      </ListToolbar>
      <Dialog
        open={filtersOpen}
        onOpenChange={(open) => {
          setFiltersOpen(open)
          if (!open) setFilterError("")
        }}
      >
        <DialogContent className="flex h-[min(40rem,calc(100dvh-2rem))] max-h-[calc(100dvh-2rem)] flex-col overflow-hidden shadow-none sm:max-w-3xl">
          <DialogHeader className="shrink-0 pr-8">
            <DialogTitle>Filter events</DialogTitle>
            <DialogDescription>
              Narrow the event list by status, type, focus area, goals, format,
              or start date and time. Events match any selected option within a
              section and all selected sections together.
            </DialogDescription>
          </DialogHeader>
          <Tabs
            value={filterTab}
            onValueChange={(value) => {
              setFilterTab(value ?? "event-type")
              setCatalogSearch("")
            }}
            className="min-h-0 w-full flex-1"
          >
            <TabsList className="h-auto w-full [scrollbar-width:none] justify-start gap-1 overflow-x-auto md:w-fit [&::-webkit-scrollbar]:hidden">
              <TabsTrigger
                value="event-type"
                className="shrink-0 px-3 py-2 data-active:shadow-none"
              >
                <CalendarDays aria-hidden="true" /> Event Type
              </TabsTrigger>
              <TabsTrigger
                value="focus-area"
                className="shrink-0 px-3 py-2 data-active:shadow-none"
              >
                <MapPin aria-hidden="true" /> Focus Area
              </TabsTrigger>
              <TabsTrigger
                value="date"
                className="shrink-0 px-3 py-2 data-active:shadow-none"
              >
                <Clock3 aria-hidden="true" /> Date
              </TabsTrigger>
              <TabsTrigger
                value="goal"
                className="shrink-0 px-3 py-2 data-active:shadow-none"
              >
                <Target aria-hidden="true" /> Goal
              </TabsTrigger>
              <TabsTrigger
                value="status"
                className="shrink-0 px-3 py-2 data-active:shadow-none"
              >
                <CircleCheck aria-hidden="true" /> Status
              </TabsTrigger>
            </TabsList>
            <TabsContent
              value="event-type"
              className="mt-4 flex min-h-0 flex-1 flex-col gap-3"
            >
              <div className="relative">
                <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
                <Input
                  value={catalogSearch}
                  onChange={(event) => setCatalogSearch(event.target.value)}
                  placeholder="Search event types"
                  aria-label="Search event types"
                  className="bg-card pl-9"
                />
              </div>
              {eventOptions.isPending ? (
                <Skeleton className="h-52 w-full" />
              ) : eventOptions.isError ? (
                <p role="alert" className="text-sm text-destructive">
                  Could not load event types.{" "}
                  <Button
                    type="button"
                    variant="link"
                    onClick={() => void eventOptions.refetch()}
                    className="h-auto p-0"
                  >
                    Try again
                  </Button>
                </p>
              ) : (
                <div className="min-h-0 flex-1 [scrollbar-width:thin] space-y-1 overflow-y-auto [&::-webkit-scrollbar-button]:hidden">
                  <button
                    type="button"
                    aria-pressed={draftFilters.eventTypeIds.length === 0}
                    onClick={() =>
                      setDraftFilters((current) => ({
                        ...current,
                        eventTypeIds: [],
                      }))
                    }
                    className={`flex w-full items-center justify-between rounded-md px-3 py-2 text-left text-sm ${draftFilters.eventTypeIds.length === 0 ? "bg-primary/10 text-primary" : "hover:bg-muted"}`}
                  >
                    All event types
                    {draftFilters.eventTypeIds.length === 0 && (
                      <Check aria-hidden="true" className="size-4" />
                    )}
                  </button>
                  {visibleCatalogItems(eventTypes).map((item) => {
                    const selected = draftFilters.eventTypeIds.includes(item.id)
                    return (
                      <button
                        key={item.id}
                        type="button"
                        aria-pressed={selected}
                        onClick={() =>
                          toggleCatalogSelection("eventTypeIds", item.id)
                        }
                        className={`flex w-full items-center justify-between rounded-md px-3 py-2 text-left text-sm ${selected ? "bg-primary/10 text-primary" : "hover:bg-muted"}`}
                      >
                        {item.name}
                        {selected && (
                          <Check aria-hidden="true" className="size-4" />
                        )}
                      </button>
                    )
                  })}
                  {visibleCatalogItems(eventTypes).length === 0 && (
                    <p className="px-3 py-6 text-center text-sm text-muted-foreground">
                      No matching event types.
                    </p>
                  )}
                </div>
              )}
            </TabsContent>
            <TabsContent
              value="focus-area"
              className="mt-4 flex min-h-0 flex-1 flex-col gap-3"
            >
              <div className="relative">
                <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
                <Input
                  value={catalogSearch}
                  onChange={(event) => setCatalogSearch(event.target.value)}
                  placeholder="Search focus areas"
                  aria-label="Search focus areas"
                  className="bg-card pl-9"
                />
              </div>
              {eventOptions.isPending ? (
                <Skeleton className="h-52 w-full" />
              ) : eventOptions.isError ? (
                <p role="alert" className="text-sm text-destructive">
                  Could not load focus areas.{" "}
                  <Button
                    type="button"
                    variant="link"
                    onClick={() => void eventOptions.refetch()}
                    className="h-auto p-0"
                  >
                    Try again
                  </Button>
                </p>
              ) : (
                <div className="min-h-0 flex-1 [scrollbar-width:thin] space-y-1 overflow-y-auto [&::-webkit-scrollbar-button]:hidden">
                  <button
                    type="button"
                    aria-pressed={draftFilters.focusAreaIds.length === 0}
                    onClick={() =>
                      setDraftFilters((current) => ({
                        ...current,
                        focusAreaIds: [],
                      }))
                    }
                    className={`flex w-full items-center justify-between rounded-md px-3 py-2 text-left text-sm ${draftFilters.focusAreaIds.length === 0 ? "bg-primary/10 text-primary" : "hover:bg-muted"}`}
                  >
                    All focus areas
                    {draftFilters.focusAreaIds.length === 0 && (
                      <Check aria-hidden="true" className="size-4" />
                    )}
                  </button>
                  {visibleCatalogItems(focusAreas).map((item) => {
                    const selected = draftFilters.focusAreaIds.includes(item.id)
                    return (
                      <button
                        key={item.id}
                        type="button"
                        aria-pressed={selected}
                        onClick={() =>
                          toggleCatalogSelection("focusAreaIds", item.id)
                        }
                        className={`flex w-full items-center justify-between rounded-md px-3 py-2 text-left text-sm ${selected ? "bg-primary/10 text-primary" : "hover:bg-muted"}`}
                      >
                        {item.name}
                        {selected && (
                          <Check aria-hidden="true" className="size-4" />
                        )}
                      </button>
                    )
                  })}
                  {visibleCatalogItems(focusAreas).length === 0 && (
                    <p className="px-3 py-6 text-center text-sm text-muted-foreground">
                      No matching focus areas.
                    </p>
                  )}
                </div>
              )}
            </TabsContent>
            <TabsContent value="date" className="mt-4 min-h-0 flex-1 space-y-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-2">
                  <Label htmlFor="event-start-from-filter">
                    Start date and time from
                  </Label>
                  <Calendar
                    id="event-start-from-filter"
                    value={filterDatePart(draftFilters.startAtFrom)}
                    timeValue={filterTimePart(draftFilters.startAtFrom, "")}
                    timeLabel="Start time from"
                    helperText="Choose the earliest event date and time"
                    onValueChange={(date) =>
                      setDraftFilters((current) => ({
                        ...current,
                        startAtFrom: date
                          ? `${date}T${filterTimePart(current.startAtFrom, "00:00")}`
                          : "",
                      }))
                    }
                    onTimeChange={(time) =>
                      setDraftFilters((current) => ({
                        ...current,
                        startAtFrom: current.startAtFrom
                          ? `${filterDatePart(current.startAtFrom)}T${time}`
                          : "",
                      }))
                    }
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="event-start-to-filter">
                    Start date and time to
                  </Label>
                  <Calendar
                    id="event-start-to-filter"
                    value={filterDatePart(draftFilters.startAtTo)}
                    timeValue={filterTimePart(draftFilters.startAtTo, "")}
                    timeLabel="Start time to"
                    helperText="Choose the latest event date and time"
                    onValueChange={(date) =>
                      setDraftFilters((current) => ({
                        ...current,
                        startAtTo: date
                          ? `${date}T${filterTimePart(current.startAtTo, "23:59")}`
                          : "",
                      }))
                    }
                    onTimeChange={(time) =>
                      setDraftFilters((current) => ({
                        ...current,
                        startAtTo: current.startAtTo
                          ? `${filterDatePart(current.startAtTo)}T${time}`
                          : "",
                      }))
                    }
                  />
                </div>
              </div>
              <p className="text-sm text-muted-foreground">
                Date and time filters use your device’s local time.
              </p>
            </TabsContent>
            <TabsContent
              value="goal"
              className="mt-4 flex min-h-0 flex-1 flex-col gap-3"
            >
              <div className="relative">
                <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
                <Input
                  value={catalogSearch}
                  onChange={(event) => setCatalogSearch(event.target.value)}
                  placeholder="Search SDGs and GNH pillars"
                  aria-label="Search goals"
                  className="bg-card pl-9"
                />
              </div>
              {eventOptions.isPending ? (
                <Skeleton className="h-52 w-full" />
              ) : eventOptions.isError ? (
                <p role="alert" className="text-sm text-destructive">
                  Could not load goals.{" "}
                  <Button
                    type="button"
                    variant="link"
                    onClick={() => void eventOptions.refetch()}
                    className="h-auto p-0"
                  >
                    Try again
                  </Button>
                </p>
              ) : (
                <div className="grid min-h-0 flex-1 grid-rows-2 gap-4 md:grid-cols-2 md:grid-rows-1">
                  {[
                    {
                      key: "sdgIds" as const,
                      title: "Sustainable Development Goals (SDGs)",
                      items: sdgs,
                    },
                    {
                      key: "gnhPillarIds" as const,
                      title: "GNH pillars",
                      items: gnhPillars,
                    },
                  ].map((group) => {
                    const items = visibleCatalogItems(group.items)
                    return (
                      <section
                        key={group.key}
                        className="flex min-h-0 flex-col gap-2"
                      >
                        <h3 className="text-sm font-medium">{group.title}</h3>
                        <div className="min-h-0 flex-1 [scrollbar-width:thin] space-y-1 overflow-y-auto [&::-webkit-scrollbar-button]:hidden">
                          <button
                            type="button"
                            aria-pressed={draftFilters[group.key].length === 0}
                            onClick={() =>
                              setDraftFilters((current) => ({
                                ...current,
                                [group.key]: [],
                              }))
                            }
                            className={`flex w-full items-center justify-between rounded-md px-3 py-2 text-left text-sm ${draftFilters[group.key].length === 0 ? "bg-primary/10 text-primary" : "hover:bg-muted"}`}
                          >
                            All{" "}
                            {group.key === "sdgIds" ? "SDGs" : "GNH pillars"}
                            {draftFilters[group.key].length === 0 && (
                              <Check aria-hidden="true" className="size-4" />
                            )}
                          </button>
                          {items.map((item) => {
                            const selected = draftFilters[group.key].includes(
                              item.id
                            )
                            return (
                              <button
                                key={item.id}
                                type="button"
                                aria-pressed={selected}
                                onClick={() =>
                                  toggleCatalogSelection(group.key, item.id)
                                }
                                className={`flex w-full items-center justify-between rounded-md px-3 py-2 text-left text-sm ${selected ? "bg-primary/10 text-primary" : "hover:bg-muted"}`}
                              >
                                {item.name}
                                {selected && (
                                  <Check
                                    aria-hidden="true"
                                    className="size-4"
                                  />
                                )}
                              </button>
                            )
                          })}
                          {items.length === 0 && (
                            <p className="px-3 py-6 text-center text-sm text-muted-foreground">
                              No matching goals.
                            </p>
                          )}
                        </div>
                      </section>
                    )
                  })}
                </div>
              )}
            </TabsContent>
            <TabsContent
              value="status"
              className="mt-4 min-h-0 flex-1 space-y-4"
            >
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-2">
                  <Label htmlFor="event-status-filter">Event status</Label>
                  <Select
                    value={draftFilters.status}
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
                    onValueChange={(value) =>
                      setDraftFilters((current) => ({
                        ...current,
                        status: (value ?? "ALL") as EventStatus | "ALL",
                      }))
                    }
                  >
                    <SelectTrigger
                      id="event-status-filter"
                      className="w-full bg-card"
                    >
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="ALL">All statuses</SelectItem>
                      <SelectItem value="DRAFT">Draft</SelectItem>
                      <SelectItem value="PENDING_APPROVAL">
                        Awaiting review
                      </SelectItem>
                      <SelectItem value="OPEN">Open</SelectItem>
                      <SelectItem value="FULL">Full</SelectItem>
                      <SelectItem value="COMPLETED">Completed</SelectItem>
                      <SelectItem value="CANCELLED">Cancelled</SelectItem>
                      <SelectItem value="REJECTED">Rejected</SelectItem>
                      <SelectItem value="ARCHIVED">Archived</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-2">
                  <Label htmlFor="event-approval-filter">
                    Approval outcome
                  </Label>
                  <Select
                    value={draftFilters.approvalStatus}
                    items={[
                      { value: "ALL", label: "All outcomes" },
                      { value: "PENDING", label: "Awaiting review" },
                      { value: "APPROVED", label: "Approved" },
                      { value: "REJECTED", label: "Rejected" },
                      { value: "NOT_SUBMITTED", label: "No approval record" },
                    ]}
                    onValueChange={(value) =>
                      setDraftFilters((current) => ({
                        ...current,
                        approvalStatus: (value ?? "ALL") as
                          EventApprovalStatus | "ALL",
                      }))
                    }
                  >
                    <SelectTrigger
                      id="event-approval-filter"
                      className="w-full bg-card"
                    >
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="ALL">All outcomes</SelectItem>
                      <SelectItem value="PENDING">Awaiting review</SelectItem>
                      <SelectItem value="APPROVED">Approved</SelectItem>
                      <SelectItem value="REJECTED">Rejected</SelectItem>
                      <SelectItem value="NOT_SUBMITTED">
                        No approval record
                      </SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-2 sm:col-span-2">
                  <Label htmlFor="event-format-filter">
                    Participation format
                  </Label>
                  <Select
                    value={draftFilters.participationFormat}
                    items={[
                      { value: "ALL", label: "All formats" },
                      { value: "IN_PERSON", label: "In person" },
                      { value: "VIRTUAL", label: "Virtual" },
                      { value: "HYBRID", label: "Hybrid" },
                    ]}
                    onValueChange={(value) =>
                      setDraftFilters((current) => ({
                        ...current,
                        participationFormat: (value ?? "ALL") as
                          EventParticipationFormat | "ALL",
                      }))
                    }
                  >
                    <SelectTrigger
                      id="event-format-filter"
                      className="w-full bg-card"
                    >
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="ALL">All formats</SelectItem>
                      <SelectItem value="IN_PERSON">In person</SelectItem>
                      <SelectItem value="VIRTUAL">Virtual</SelectItem>
                      <SelectItem value="HYBRID">Hybrid</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              </div>
            </TabsContent>
          </Tabs>
          {filterError && (
            <p role="alert" className="text-sm text-destructive">
              {filterError}
            </p>
          )}
          <DialogFooter className="mt-auto shrink-0 sm:justify-between">
            <Button
              type="button"
              variant="ghost"
              onClick={() => {
                setDraftFilters(createEmptyEventListFilters())
                setFilterError("")
              }}
              className="sm:mr-auto"
            >
              Clear all
            </Button>
            <div className="flex flex-col-reverse gap-2 sm:flex-row">
              <Button
                type="button"
                variant="outline"
                onClick={() => setFiltersOpen(false)}
              >
                Cancel
              </Button>
              <Button type="button" onClick={applyFilters}>
                Apply filters
              </Button>
            </div>
          </DialogFooter>
        </DialogContent>
      </Dialog>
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
          filtered={hasActiveFilters}
          onReset={clearAllFilters}
          createAction={
            access.can("events.create") &&
            showEmptyStateCreateAction && (
              <Button
                nativeButton={false}
                render={<Link href="/dashboard/events/new" />}
                className="gap-2"
              >
                <Plus className="size-4" />
                Add events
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
                  <TableHead>Hour</TableHead>
                  <TableHead>Event status</TableHead>
                  <TableHead className="w-12 text-right">Action</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {records.map((event) => {
                  const ownsEvent =
                    currentUser.data?.id === event.created_by_user_id
                  const canManage =
                    ownsEvent ||
                    (event.status !== "REJECTED" &&
                      access.can("events.manage_all"))
                  const draft =
                    event.status === "DRAFT" || event.status === "REJECTED"
                  const published =
                    event.status === "OPEN" || event.status === "FULL"
                  const upcoming =
                    published &&
                    event.start_at !== null &&
                    clientNow !== undefined &&
                    Date.parse(event.start_at) > clientNow
                  const noProtectedHistory =
                    event.has_protected_history === false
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
                    canManage &&
                    upcoming &&
                    noProtectedHistory &&
                    !event.change_request_pending &&
                    access.can("events.publish")
                  const canDelete =
                    canManage &&
                    noProtectedHistory &&
                    event.status !== "PENDING_APPROVAL" &&
                    event.status !== "ARCHIVED" &&
                    (!event.change_request_pending ||
                      event.status === "CANCELLED") &&
                    access.can("events.delete")
                  const canReview =
                    event.status === "PENDING_APPROVAL" &&
                    access.can("events.approve")
                  const canCancel =
                    canManage &&
                    (published || event.status === "PENDING_APPROVAL") &&
                    access.can("events.cancel")
                  return (
                    <TableRow key={event.id}>
                      <TableCell className="w-[250px] max-w-[250px] overflow-hidden">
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
                      <TableCell>{event.participated_count}</TableCell>
                      <TableCell>
                        {event.service_hours !== null
                          ? `${Number(event.service_hours).toLocaleString()} hrs`
                          : "Not set"}
                      </TableCell>
                      <TableCell>
                        <StatusBadge>{eventDisplayStatus(event)}</StatusBadge>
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
                            {canReview && (
                              <>
                                <DropdownMenuItem
                                  onClick={() => openAction("APPROVE", event)}
                                >
                                  <Check
                                    className="size-4"
                                    aria-hidden="true"
                                  />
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
                                  <Trash2
                                    className="size-4"
                                    aria-hidden="true"
                                  />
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
                      : action?.kind === "PUBLISH"
                        ? `${publishLabel}?`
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
                      : action?.kind === "PUBLISH"
                        ? needsApproval
                          ? `"${action.event.title}" will become visible to its audience after approval.`
                          : `"${action.event.title}" will become visible to its selected audience.`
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
                            : publishLabel}
              </Button>
            </div>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
    </main>
  )
}
