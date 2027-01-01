"use client"

import { BannerPattern } from "@/components/banner-pattern"
import { ListToolbar } from "@/components/list-toolbar"
import { SearchField } from "@/components/search-field"
import {
  EventBannerBackground,
  eventGridBannerSizes,
} from "@/features/events/components/event-banner-background"

import { StatusBadge } from "@/components/ui/status-badge"
import { Badge } from "@/components/ui/badge"
import { useDeferredValue, useEffect, useRef, useState } from "react"
import Link from "next/link"
import { useQueries } from "@tanstack/react-query"
import { CalendarDays, Compass, MapPin, UsersRound } from "lucide-react"

import { ListEmptyState } from "@/components/empty-state"
import { PageTitle } from "@/components/page-title"
import { Button, buttonVariants } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import {
  useMyEventParticipationFeed,
  useMyEventParticipationSummary,
} from "@/features/events/hooks/use-events"
import {
  eventKeys,
  getEventAttachmentDownloadUrl,
  type EventParticipationPeriod,
} from "@/features/events/api/events-api"
import { AttendanceCheckInCard } from "@/features/events/components/attendance-qr-scanner"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { volunteerEventFeedbackPath } from "@/features/events/lib/event-feedback"
import {
  eventDateParts,
  formatEventDate,
} from "@/features/events/lib/event-time"

export function MyParticipationPage() {
  return (
    <PermissionGate permissions="activities.read">
      <MyParticipationContent />
    </PermissionGate>
  )
}

function MyParticipationContent() {
  const [period, setPeriod] = useState<EventParticipationPeriod>("ALL")
  const [search, setSearch] = useState("")
  const loadMoreRef = useRef<HTMLDivElement>(null)
  const currentUser = useCurrentUser()
  const canGiveFeedback = currentUser.data?.permissions.includes(
    "registrations.create"
  )
  const query = useMyEventParticipationFeed(period, useDeferredValue(search))
  const summaryQuery = useMyEventParticipationSummary()
  const events = query.data?.pages.flatMap((page) => page.data) ?? []
  const bannerQueries = useQueries({
    queries: events.map((event) => ({
      queryKey: [
        ...eventKeys.detail(event.event_id),
        "participation-banner",
        currentUser.data?.id ?? "signed-out",
        event.banner_image?.id,
      ],
      queryFn: async () =>
        (
          await getEventAttachmentDownloadUrl(
            event.event_id,
            event.banner_image!.id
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
  const upcomingCount = summaryQuery.data?.data.upcoming_events
  const awaitingAttendanceCount =
    summaryQuery.data?.data.attendance_days_awaiting_confirmation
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
  return (
    <main className="w-full min-w-0 p-5 sm:p-7 lg:p-8">
      <header className="mb-6">
        <PageTitle icon={Compass}>My participation</PageTitle>
        <p className="mt-1 text-sm text-muted-foreground">
          Manage your event registrations and review your attendance.
        </p>
      </header>

      <section
        className="mb-6 grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_minmax(320px,1.4fr)]"
        aria-label="Participation summary"
      >
        <div className="relative min-w-0 rounded-xl border bg-card p-4 sm:p-5">
          <BannerPattern variant="corner" />
          <p className="relative flex items-center gap-2 text-sm text-muted-foreground">
            <CalendarDays className="size-4 shrink-0" aria-hidden="true" />
            Upcoming events
          </p>
          <p className="relative mt-2 text-2xl font-semibold tabular-nums sm:mt-3 sm:text-3xl">
            {upcomingCount ?? "—"}
          </p>
          <p className="relative mt-1 text-xs text-muted-foreground sm:text-sm">
            Events you are registered for
          </p>
        </div>
        <div className="relative min-w-0 rounded-xl border bg-card p-4 sm:p-5">
          <BannerPattern variant="corner" />
          <p className="relative flex items-center gap-2 text-sm text-muted-foreground">
            <UsersRound className="size-4 shrink-0" aria-hidden="true" />
            Awaiting attendance
          </p>
          <p className="relative mt-2 text-2xl font-semibold tabular-nums sm:mt-3 sm:text-3xl">
            {awaitingAttendanceCount ?? "—"}
          </p>
          <p className="relative mt-1 text-xs text-muted-foreground sm:text-sm">
            Past event days without a final attendance mark
          </p>
        </div>
        {/* At the venue, scanning is the main task, so it leads on phones. */}
        <div className="col-span-2 min-w-0 xl:col-span-1 max-sm:order-first [&>*]:h-full">
          <AttendanceCheckInCard />
        </div>
      </section>

      <Tabs
        value={period}
        onValueChange={(value) => {
          if (
            value === "ALL" ||
            value === "UPCOMING" ||
            value === "COMPLETED"
          ) {
            setPeriod(value)
          }
        }}
        className="mb-4"
      >
        <TabsList aria-label="Participation event filters">
          <TabsTrigger value="ALL">All</TabsTrigger>
          <TabsTrigger value="UPCOMING">Upcoming events</TabsTrigger>
          <TabsTrigger value="COMPLETED">Completed</TabsTrigger>
        </TabsList>
      </Tabs>

      <ListToolbar
        onRefresh={() => {
          void query.refetch()
          void summaryQuery.refetch()
        }}
        refreshing={query.isFetching || summaryQuery.isFetching}
        className="mb-5"
        primaryControl={
          <SearchField
            label="Search participation events"
            placeholder="Search events"
            value={search}
            onChange={(next) => {
              setSearch(next)
            }}
          />
        }
      />

      {query.isError && !query.data ? (
        <div role="alert" className="rounded-xl border bg-card p-5">
          <p>{query.error.message || "Could not load your participation."}</p>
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
            <Skeleton key={index} className="h-80 rounded-xl" />
          ))}
        </div>
      ) : events.length === 0 ? (
        <ListEmptyState
          icon={CalendarDays}
          title="No registered events yet"
          description="Events you register for will appear here."
          filtered={Boolean(search.trim() || period !== "ALL")}
          onReset={() => {
            setSearch("")
            setPeriod("ALL")
          }}
          createAction={
            <Button
              variant="outline"
              nativeButton={false}
              render={<Link href="/dashboard/volunteer-events" />}
            >
              Discover events
            </Button>
          }
        />
      ) : (
        <>
          <div className="grid items-stretch gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {events.map((event, eventIndex) => {
              const date = eventDateParts(
                event.event_start_at,
                event.timezone_name
              )
              const bannerUrl = bannerQueries[eventIndex]?.data
              const completed =
                event.event_status === "COMPLETED" ||
                event.event_status === "ARCHIVED"
              const spotsLeft =
                event.capacity === null
                  ? null
                  : Math.max(event.capacity - event.registered_count, 0)
              return (
                <article
                  key={event.event_id}
                  className="flex min-w-0 flex-col overflow-hidden rounded-xl border bg-card"
                >
                  <div className="relative h-36 overflow-hidden">
                    <div
                      role={bannerUrl ? "img" : undefined}
                      aria-label={
                        bannerUrl ? `${event.event_title} banner` : undefined
                      }
                      className="absolute inset-0"
                    >
                      <EventBannerBackground
                        imageUrl={bannerUrl}
                        theme={event.banner_theme}
                        seed={event.event_title}
                        sizes={eventGridBannerSizes}
                      />
                    </div>
                    <div className="absolute top-3 left-3 flex size-11 flex-col items-center justify-center rounded-lg bg-background/90 text-center shadow-sm">
                      <span className="text-[0.625rem] leading-none font-semibold uppercase">
                        {date.month}
                      </span>
                      <span className="text-lg leading-tight font-semibold">
                        {date.day}
                      </span>
                    </div>
                    <StatusBadge className="absolute top-3 right-3">
                      {event.registration_status === "WAITLISTED"
                        ? "Waitlisted"
                        : completed
                          ? "Completed"
                          : "Registered"}
                    </StatusBadge>
                  </div>
                  <div className="flex flex-1 flex-col p-4">
                    <Badge variant="secondary" className="w-fit">
                      {event.event_type_name}
                    </Badge>
                    <h2 className="mt-3 text-lg font-semibold">
                      {event.event_title}
                    </h2>
                    {event.event_description && (
                      <div
                        className="mt-1 line-clamp-2 min-h-10 text-sm text-muted-foreground [&_*]:inline"
                        dangerouslySetInnerHTML={{
                          __html: event.event_description,
                        }}
                      />
                    )}
                    <div className="mt-4 grid gap-2 text-sm text-muted-foreground">
                      <p className="flex items-center gap-2">
                        <CalendarDays className="size-4 shrink-0" />
                        {formatEventDate(
                          event.event_start_at,
                          event.timezone_name
                        )}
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
                        ) : (
                          "Location to be announced"
                        )}
                      </div>
                      {event.registration_status === "WAITLISTED" ? (
                        <p className="text-xs">
                          You’re on the waitlist. We’ll notify you if a place
                          opens.
                        </p>
                      ) : (
                        <p className="text-xs">
                          Attendance:{" "}
                          {event.attendance_review_required
                            ? "Pending coordinator review"
                            : event.attendance_status
                                .replaceAll("_", " ")
                                .toLowerCase()}
                        </p>
                      )}
                    </div>
                    <div className="mt-4">
                      <div className="flex justify-between text-xs text-muted-foreground">
                        <span>{event.registered_count} registered</span>
                        <span>
                          {spotsLeft === null
                            ? "No capacity limit"
                            : `${spotsLeft} spots left`}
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
                    <div className="mt-auto grid gap-2 pt-4">
                      <Button
                        variant="outline"
                        nativeButton={false}
                        render={
                          <Link
                            href={`/dashboard/volunteer-events/${event.event_id}`}
                          />
                        }
                      >
                        View details
                      </Button>
                      {(event.feedback ||
                        (completed &&
                          event.attendance_status === "PRESENT" &&
                          !event.attendance_review_required &&
                          canGiveFeedback)) && (
                        <Link
                          className={buttonVariants({
                            variant: event.feedback ? "outline" : "default",
                          })}
                          href={volunteerEventFeedbackPath(event.event_id)}
                        >
                          {event.feedback ? "View feedback" : "Give feedback"}
                        </Link>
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
