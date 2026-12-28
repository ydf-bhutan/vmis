"use client"

import { useRouter } from "next/navigation"
import { showScheduleConflict } from "@/features/events/lib/event-form-errors"

import { ListToolbar } from "@/components/list-toolbar"
import { SearchField } from "@/components/search-field"
import {
  EventBannerBackground,
  eventGridBannerSizes,
} from "@/features/events/components/event-banner-background"

import { StatusBadge } from "@/components/ui/status-badge"

import { useDeferredValue, useEffect, useRef, useState } from "react"
import { useMutation, useQueries, useQueryClient } from "@tanstack/react-query"
import Link from "next/link"
import {
  Bookmark,
  BookmarkCheck,
  CalendarDays,
  Compass,
  MapPin,
  LayoutGrid,
  List,
  RefreshCcw,
} from "lucide-react"
import { toast } from "sonner"

import { ListEmptyState } from "@/components/empty-state"
import { PageTitle } from "@/components/page-title"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Skeleton } from "@/components/ui/skeleton"
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import {
  ParticipationNotice,
  ParticipationRequirementsDialog,
} from "@/features/registration/components/participation-notice"
import { useMyOnboarding } from "@/features/registration/hooks/use-my-onboarding"
import { ApiError } from "@/lib/api/http"
import { richTextToPlainText } from "@/lib/description"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import {
  eventKeys,
  removeSavedVolunteerEvent,
  getEventAttachmentDownloadUrl,
  joinEventWaitlist,
  registerForEvent,
  saveVolunteerEvent,
  type VolunteerEventView,
} from "@/features/events/api/events-api"
import { useVolunteerOpportunities } from "@/features/events/hooks/use-events"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import {
  eventDateParts,
  formatEventDate,
} from "@/features/events/lib/event-time"

export function VolunteerEventsPage() {
  return (
    <PermissionGate permissions="activities.read">
      <VolunteerEventsContent />
    </PermissionGate>
  )
}

function VolunteerEventsContent() {
  const router = useRouter()
  const access = usePermissions()
  const onboarding = useMyOnboarding()
  const [requirementsOpen, setRequirementsOpen] = useState(false)
  const [joiningEvent, setJoiningEvent] = useState<string | null>(null)
  const joinIntent = useRef<symbol | null>(null)
  const [view, setView] = useState<VolunteerEventView>("ALL")
  const [search, setSearch] = useState("")
  const [participationFormat, setParticipationFormat] = useState("ALL")
  const [layout, setLayout] = useState<"grid" | "list">("grid")
  const [now, setNow] = useState(() => Date.now())
  const deferredSearch = useDeferredValue(search)
  const loadMoreRef = useRef<HTMLDivElement>(null)
  const queryClient = useQueryClient()
  const currentUser = useCurrentUser()
  const query = useVolunteerOpportunities(
    view,
    deferredSearch,
    participationFormat
  )
  const events = query.data?.pages.flatMap((page) => page.data) ?? []
  const grid =
    layout === "grid"
      ? "grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4"
      : "grid gap-3"
  const cardClass =
    layout === "list"
      ? "flex min-w-0 flex-col overflow-hidden rounded-xl border bg-card sm:flex-row"
      : "flex min-w-0 flex-col overflow-hidden rounded-xl border bg-card"
  const bannerClass =
    layout === "list"
      ? "relative h-36 overflow-hidden sm:h-auto sm:w-56 sm:shrink-0"
      : "relative h-36 overflow-hidden"
  useEffect(() => {
    const interval = window.setInterval(() => setNow(Date.now()), 60_000)
    return () => {
      window.clearInterval(interval)
      joinIntent.current = null
    }
  }, [])
  const bannerQueries = useQueries({
    queries: events.map((event) => ({
      queryKey: [
        ...eventKeys.detail(event.id),
        "banner-preview",
        currentUser.data?.id ?? "signed-out",
        event.banner_image?.id,
      ],
      queryFn: async ({ signal }) =>
        (
          await getEventAttachmentDownloadUrl(
            event.id,
            event.banner_image!.id,
            signal
          )
        ).download_url,
      enabled: Boolean(event.banner_image?.id && currentUser.data?.id),
    })),
  })
  const {
    hasNextPage,
    isFetching,
    isFetchingNextPage,
    isFetchNextPageError,
    fetchNextPage,
  } = query
  useEffect(() => {
    const sentinel = loadMoreRef.current
    if (!sentinel || !hasNextPage || isFetching || isFetchNextPageError) return
    if (!("IntersectionObserver" in window)) {
      void fetchNextPage()
      return
    }
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) void fetchNextPage()
      },
      { rootMargin: "300px" }
    )
    observer.observe(sentinel)
    return () => observer.disconnect()
  }, [hasNextPage, isFetching, isFetchNextPageError, fetchNextPage])
  const mutation = useMutation({
    mutationFn: ({ id, waitlist }: { id: string; waitlist: boolean }) =>
      waitlist ? joinEventWaitlist(id) : registerForEvent(id),
    onSuccess: async (registration) => {
      toast.success(
        registration.status === "WAITLISTED"
          ? "You have joined the waitlist. We’ll let you know when your place is confirmed."
          : "You are registered for this event."
      )
      await queryClient.invalidateQueries({ queryKey: eventKeys.all })
    },
    onError: async (error: Error) => {
      if (error instanceof ApiError && error.status === 403) {
        const result = await onboarding.refetch()
        if (result.data && !result.data.volunteer.eligible_for_participation) {
          setRequirementsOpen(true)
          return
        }
      }
      if (showScheduleConflict(error, router.push)) return
      toast.error(error.message || "Could not update your registration.")
    },
  })
  const savedMutation = useMutation({
    mutationFn: ({ id, saved }: { id: string; saved: boolean }) =>
      saved ? removeSavedVolunteerEvent(id) : saveVolunteerEvent(id),
    onSuccess: async (_result, variables) => {
      toast.success(
        variables.saved ? "Event removed from saved events." : "Event saved."
      )
      await queryClient.invalidateQueries({ queryKey: eventKeys.all })
    },
    onError: (error: Error) =>
      toast.error(error.message || "Could not update saved events."),
  })

  async function joinEvent(id: string, waitlist: boolean) {
    if (joinIntent.current) return
    const intent = Symbol()
    joinIntent.current = intent
    setJoiningEvent(id)
    try {
      const result = await onboarding.refetch({ cancelRefetch: false })
      if (joinIntent.current !== intent) return
      if (result.isError || !result.data) {
        toast.error(
          "Could not check your participation requirements. Please try again."
        )
        return
      }
      if (!result.data.volunteer.eligible_for_participation) {
        setRequirementsOpen(true)
        return
      }
      await mutation.mutateAsync({ id, waitlist }).catch(() => undefined)
    } finally {
      if (joinIntent.current === intent) {
        joinIntent.current = null
        setJoiningEvent(null)
      }
    }
  }

  return (
    <main className="w-full min-w-0 p-5 sm:p-7 lg:p-8">
      <div className="mb-6">
        <PageTitle icon={Compass}>Discover events</PageTitle>
        <p className="mt-1 text-sm text-muted-foreground">
          Browse published events across Organizations / Institutions and
          Dzongkhags.
        </p>
      </div>
      <ParticipationNotice />
      <ParticipationRequirementsDialog
        open={requirementsOpen}
        onOpenChange={setRequirementsOpen}
      />
      <Tabs
        value={view}
        onValueChange={(value) => {
          if (value === "ALL" || value === "DESIGNATED" || value === "SAVED") {
            setView(value)
          }
        }}
        className="mb-4"
      >
        <TabsList aria-label="Event views">
          <TabsTrigger value="ALL">All events</TabsTrigger>
          <TabsTrigger value="DESIGNATED">Targeted to me</TabsTrigger>
          <TabsTrigger value="SAVED">Saved</TabsTrigger>
        </TabsList>
      </Tabs>
      <ListToolbar
        className="mb-5"
        actions={
          <>
            <Button
              variant="outline"
              size="icon"
              aria-label="Refresh events"
              onClick={() => void query.refetch()}
              disabled={isFetching}
            >
              <RefreshCcw className={isFetching ? "animate-spin" : ""} />
            </Button>
            <Button
              variant={layout === "grid" ? "secondary" : "ghost"}
              size="icon"
              aria-label="Card view"
              aria-pressed={layout === "grid"}
              onClick={() => setLayout("grid")}
            >
              <LayoutGrid />
            </Button>
            <Button
              variant={layout === "list" ? "secondary" : "ghost"}
              size="icon"
              aria-label="List view"
              aria-pressed={layout === "list"}
              onClick={() => setLayout("list")}
            >
              <List />
            </Button>
          </>
        }
        primaryControl={
          <SearchField
            label="Search events by name or keyword"
            value={search}
            onChange={(next) => {
              setSearch(next)
            }}
          />
        }
      >
        <Select
          value={participationFormat}
          onValueChange={(value) => {
            if (value) setParticipationFormat(value)
          }}
        >
          <SelectTrigger aria-label="Filter by event format" className="w-40">
            <SelectValue>
              {participationFormat === "IN_PERSON"
                ? "In person"
                : participationFormat === "VIRTUAL"
                  ? "Virtual"
                  : participationFormat === "HYBRID"
                    ? "Hybrid"
                    : "All formats"}
            </SelectValue>
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="ALL">All formats</SelectItem>
            <SelectItem value="IN_PERSON">In person</SelectItem>
            <SelectItem value="VIRTUAL">Virtual</SelectItem>
            <SelectItem value="HYBRID">Hybrid</SelectItem>
          </SelectContent>
        </Select>
      </ListToolbar>
      {query.isError && !query.data ? (
        <div role="alert" className="rounded-xl border bg-card p-5">
          <p>{query.error.message || "Could not load events."}</p>
          <Button
            variant="outline"
            className="mt-3"
            onClick={() => void query.refetch()}
          >
            Retry
          </Button>
        </div>
      ) : query.isPending ? (
        <div className={grid} aria-busy="true" aria-label="Loading events">
          {Array.from({ length: layout === "grid" ? 4 : 2 }, (_, index) => (
            <div key={index} aria-hidden="true" className={cardClass}>
              <div className={`${bannerClass} bg-muted`}>
                <Skeleton className="absolute top-3 left-3 size-11 bg-background/80" />
              </div>
              <div className="min-w-0 flex-1 p-4">
                <Skeleton className="h-5 w-28" />
                <Skeleton className="mt-3 h-6 w-3/4" />
                <Skeleton className="mt-2 h-8 w-full" />
                <Skeleton className="mt-4 h-4 w-4/5" />
                <Skeleton className="mt-2 h-4 w-3/5" />
                <Skeleton className="mt-4 h-3 w-full" />
                <Skeleton
                  className={
                    layout === "list"
                      ? "mt-4 ml-auto h-8 w-36"
                      : "mt-4 h-8 w-full"
                  }
                />
              </div>
            </div>
          ))}
        </div>
      ) : events.length === 0 ? (
        <ListEmptyState
          icon={CalendarDays}
          title={
            view === "SAVED"
              ? "You have no saved events"
              : view === "DESIGNATED"
                ? "No events targeted to you"
                : "No events open for registration"
          }
          description={
            view === "SAVED"
              ? "Save an event to find it here later."
              : "Published events will appear here when registration opens."
          }
          filtered={Boolean(search.trim()) || participationFormat !== "ALL"}
          onReset={() => {
            setSearch("")
            setParticipationFormat("ALL")
          }}
          createAction={
            view !== "ALL" && (
              <Button variant="outline" onClick={() => setView("ALL")}>
                Browse all events
              </Button>
            )
          }
        />
      ) : (
        <>
          <div
            className={grid}
            aria-busy={isFetching || deferredSearch !== search}
          >
            {events.map((event, eventIndex) => {
              const bannerUrl = bannerQueries[eventIndex]?.data
              const canJoin =
                access.can("registrations.create") &&
                !event.current_user_registered &&
                !event.current_user_waitlisted &&
                event.audience_matches &&
                (event.status === "OPEN" || event.status === "FULL") &&
                Boolean(
                  event.registration_closes_at &&
                  new Date(event.registration_closes_at).getTime() >= now
                ) &&
                Boolean(event.end_at && new Date(event.end_at).getTime() > now)
              return (
                <article key={event.id} className={cardClass}>
                  <div
                    role={bannerUrl ? "img" : undefined}
                    aria-label={bannerUrl ? `${event.title} banner` : undefined}
                    className={bannerClass}
                  >
                    <EventBannerBackground
                      imageUrl={bannerUrl}
                      theme={event.banner_theme}
                      seed={event.title}
                      sizes={
                        layout === "list"
                          ? "(min-width: 40rem) 14rem, 100vw"
                          : eventGridBannerSizes
                      }
                    />
                    <div className="absolute top-3 left-3 flex size-11 flex-col items-center justify-center rounded-lg bg-background/90 text-center shadow-sm">
                      <span className="text-[0.625rem] leading-none font-semibold uppercase">
                        {
                          eventDateParts(event.start_at, event.timezone_name)
                            .month
                        }
                      </span>
                      <span className="text-lg leading-tight font-semibold">
                        {
                          eventDateParts(event.start_at, event.timezone_name)
                            .day
                        }
                      </span>
                    </div>
                    <Button
                      type="button"
                      variant="secondary"
                      size="icon"
                      className="absolute top-3 right-3 bg-background/90 shadow-sm hover:bg-background"
                      aria-label={
                        event.is_saved ? "Remove saved event" : "Save event"
                      }
                      title={
                        event.is_saved ? "Remove saved event" : "Save event"
                      }
                      disabled={savedMutation.isPending}
                      onClick={() =>
                        savedMutation.mutate({
                          id: event.id,
                          saved: event.is_saved,
                        })
                      }
                    >
                      {event.is_saved ? (
                        <BookmarkCheck className="size-4" />
                      ) : (
                        <Bookmark className="size-4" />
                      )}
                    </Button>
                  </div>
                  <div className="flex min-w-0 flex-1 flex-col p-4">
                    <div className="flex flex-wrap gap-2">
                      <Badge variant="secondary">{event.event_type_name}</Badge>
                      <StatusBadge>
                        {event.current_user_registered
                          ? "Registered"
                          : event.current_user_waitlisted
                            ? "Waitlisted"
                            : event.status === "COMPLETED" ||
                                event.status === "ARCHIVED"
                              ? "Completed"
                              : event.status === "FULL"
                                ? "Full"
                                : "Registration open"}
                      </StatusBadge>
                      {event.audience_scope === "ALL_VOLUNTEERS" && (
                        <Badge variant="outline">National</Badge>
                      )}
                      {!event.audience_matches &&
                        !event.current_user_registered &&
                        !event.current_user_waitlisted && (
                          <StatusBadge>Registration restricted</StatusBadge>
                        )}
                    </div>
                    <h2 className="mt-3 text-lg font-semibold">
                      {event.title}
                    </h2>
                    {event.description && (
                      <div
                        className="mt-1 line-clamp-2 min-h-10 text-sm text-muted-foreground [&_*]:inline"
                        dangerouslySetInnerHTML={{ __html: event.description }}
                      />
                    )}
                    <div className="mt-4 grid gap-2 text-sm text-muted-foreground">
                      <p className="flex items-center gap-2">
                        <CalendarDays className="size-4 shrink-0" />
                        {formatEventDate(event.start_at, event.timezone_name)}
                      </p>
                      <div className="flex items-start gap-2">
                        <MapPin className="size-4 shrink-0" />
                        {event.venue_name ? (
                          <span
                            className="block w-0 min-w-0 flex-1 overflow-hidden text-ellipsis whitespace-nowrap"
                            title={richTextToPlainText(event.venue_name)}
                          >
                            {richTextToPlainText(event.venue_name)}
                          </span>
                        ) : event.participation_format === "VIRTUAL" ? (
                          "Online"
                        ) : (
                          "Location to be announced"
                        )}
                      </div>
                    </div>
                    <div className="mt-4">
                      <div className="flex justify-between text-xs text-muted-foreground">
                        <span>{event.registered_count} registered</span>
                        <span>
                          {event.capacity === null
                            ? "No capacity limit"
                            : `${Math.max(event.capacity - event.registered_count, 0)} spots left`}
                        </span>
                      </div>
                      {event.capacity !== null && (
                        <div
                          className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-muted"
                          role="img"
                          aria-label={`${event.registered_count} of ${event.capacity} spots filled`}
                        >
                          <div
                            className="h-full rounded-full bg-primary"
                            style={{
                              width: `${Math.min((event.registered_count / event.capacity) * 100, 100)}%`,
                            }}
                          />
                        </div>
                      )}
                    </div>
                    <div
                      className={
                        layout === "list"
                          ? "mt-auto flex flex-col gap-2 pt-4 sm:flex-row sm:justify-end"
                          : "mt-auto grid grid-cols-2 gap-2 pt-4"
                      }
                    >
                      <Button
                        variant="outline"
                        className={
                          layout === "list"
                            ? "sm:min-w-36"
                            : canJoin
                              ? undefined
                              : "col-span-2"
                        }
                        nativeButton={false}
                        render={
                          <Link
                            href={`/dashboard/volunteer-events/${event.id}`}
                          />
                        }
                      >
                        View details
                      </Button>
                      {canJoin && (
                        <Button
                          className={
                            layout === "list" ? "sm:min-w-36" : undefined
                          }
                          disabled={joiningEvent !== null}
                          loading={joiningEvent === event.id}
                          onClick={() =>
                            void joinEvent(event.id, event.status === "FULL")
                          }
                        >
                          {event.status === "FULL"
                            ? "Join waitlist"
                            : "Participate"}
                        </Button>
                      )}
                    </div>
                  </div>
                </article>
              )
            })}
          </div>
          {hasNextPage && (
            <div ref={loadMoreRef} aria-hidden="true" className="h-px" />
          )}
          {isFetchingNextPage && (
            <p
              role="status"
              className="mt-4 text-center text-sm text-muted-foreground"
            >
              Loading more events…
            </p>
          )}
          {isFetchNextPageError && (
            <div role="alert" className="mt-4 text-center text-sm">
              <p>Could not load more events.</p>
              <Button
                variant="outline"
                className="mt-2"
                onClick={() => void fetchNextPage()}
              >
                Retry
              </Button>
            </div>
          )}
        </>
      )}
    </main>
  )
}
