"use client"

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
  Search,
} from "lucide-react"
import { toast } from "sonner"

import { ListEmptyState } from "@/components/empty-state"
import { PageTitle } from "@/components/page-title"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Skeleton } from "@/components/ui/skeleton"
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { ParticipationNotice } from "@/features/registration/components/participation-notice"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import {
  eventKeys,
  removeSavedVolunteerEvent,
  getEventAttachmentDownloadUrl,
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
  const access = usePermissions()
  const [view, setView] = useState<VolunteerEventView>("ALL")
  const [search, setSearch] = useState("")
  const deferredSearch = useDeferredValue(search)
  const loadMoreRef = useRef<HTMLDivElement>(null)
  const queryClient = useQueryClient()
  const currentUser = useCurrentUser()
  const query = useVolunteerOpportunities(view, deferredSearch)
  const events = query.data?.pages.flatMap((page) => page.data) ?? []
  const bannerQueries = useQueries({
    queries: events.map((event) => ({
      queryKey: [
        ...eventKeys.detail(event.id),
        "banner-preview",
        currentUser.data?.id ?? "signed-out",
        event.banner_image?.id,
      ],
      queryFn: async () =>
        (await getEventAttachmentDownloadUrl(event.id, event.banner_image!.id))
          .download_url,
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
    mutationFn: ({ id }: { id: string }) => registerForEvent(id),
    onSuccess: async () => {
      toast.success("You are registered for this event.")
      await queryClient.invalidateQueries({ queryKey: eventKeys.all })
    },
    onError: (error: Error) =>
      toast.error(error.message || "Could not update your registration."),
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
          <TabsTrigger value="DESIGNATED">
            My Organizations / Institutions
          </TabsTrigger>
          <TabsTrigger value="SAVED">Saved</TabsTrigger>
        </TabsList>
      </Tabs>
      <div className="mb-5 flex flex-wrap items-center gap-3">
        <div className="relative w-full max-w-md">
          <Search className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            value={search}
            onChange={(change) => {
              setSearch(change.target.value)
            }}
            placeholder="Search events by name or keyword"
            aria-label="Search events by name or keyword"
            className="pl-9"
          />
        </div>
        <p className="text-sm text-muted-foreground">
          {view === "DESIGNATED"
            ? "Events designated for your active primary Organization / Institution."
            : view === "SAVED"
              ? "Events you have saved."
              : "All upcoming events, including national, Organization / Institution and Dzongkhag events."}
        </p>
      </div>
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
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {Array.from({ length: 12 }, (_, index) => (
            <Skeleton key={index} className="h-48 rounded-xl" />
          ))}
        </div>
      ) : events.length === 0 ? (
        <ListEmptyState
          icon={CalendarDays}
          title={
            view === "SAVED"
              ? "You have no saved events"
              : view === "DESIGNATED"
                ? "No events for your Organization / Institution"
                : "No events open for registration"
          }
          description={
            view === "SAVED"
              ? "Save an event to find it here later."
              : "Published events will appear here when registration opens."
          }
          filtered={Boolean(search.trim())}
          onReset={() => setSearch("")}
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
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {events.map((event, eventIndex) => {
              const bannerUrl = bannerQueries[eventIndex]?.data
              return (
                <article
                  key={event.id}
                  className="flex flex-col overflow-hidden rounded-xl border bg-card"
                >
                  <div
                    role={bannerUrl ? "img" : undefined}
                    aria-label={bannerUrl ? `${event.title} banner` : undefined}
                    className={`relative h-36 overflow-hidden ${bannerUrl ? "bg-cover bg-center" : "bg-gradient-to-br from-orange-50 via-amber-100 to-orange-200"}`}
                    style={
                      bannerUrl
                        ? {
                            backgroundImage: `linear-gradient(90deg, rgba(255,255,255,.94), rgba(255,255,255,.35)), url("${bannerUrl}")`,
                          }
                        : undefined
                    }
                  >
                    <div className="absolute inset-x-0 bottom-0 h-1/2 bg-gradient-to-r from-orange-600/70 via-orange-400/25 to-transparent [clip-path:polygon(0_20%,24%_42%,52%_100%,78%_35%,100%_0,100%_100%,0_100%)]" />
                    <div className="absolute top-3 left-3 flex size-11 flex-col items-center justify-center rounded-lg bg-background/90 text-center shadow-sm">
                      <span className="text-[10px] leading-none font-semibold uppercase">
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
                  <div className="flex flex-1 flex-col p-4">
                    <div className="flex flex-wrap gap-2">
                      <Badge variant="secondary">{event.event_type_name}</Badge>
                      <StatusBadge>
                        {event.current_user_registered
                          ? "Registered"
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
                        !event.current_user_registered && (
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
                          <div
                            className="line-clamp-2 min-w-0 [&_*]:inline"
                            dangerouslySetInnerHTML={{
                              __html: event.venue_name,
                            }}
                          />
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
                    <div className="mt-auto grid grid-cols-2 gap-2 pt-4">
                      <Button
                        variant="outline"
                        className={
                          event.current_user_registered ||
                          event.status !== "OPEN" ||
                          !event.audience_matches
                            ? "col-span-2"
                            : undefined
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
                      {access.can("registrations.create") &&
                        !event.current_user_registered &&
                        event.audience_matches &&
                        event.status === "OPEN" && (
                          <Button
                            disabled={
                              mutation.isPending ||
                              (event.capacity !== null &&
                                event.registered_count >= event.capacity)
                            }
                            onClick={() => mutation.mutate({ id: event.id })}
                          >
                            {event.capacity !== null &&
                            event.registered_count >= event.capacity
                              ? "Full"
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
