"use client"

import Link from "next/link"
import { useInfiniteQuery } from "@tanstack/react-query"
import { ArrowUpRight, CalendarDays, ChevronDown, Clock } from "lucide-react"

import { EmptyState } from "@/components/empty-state"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardFooter, CardHeader } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import {
  listPublicEvents,
  type PublicEventSummary,
} from "@/features/events/api/public-events-api"
import {
  eventDateKey,
  eventDateParts,
  formatEventDate,
} from "@/features/events/lib/event-time"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { cn } from "@/lib/utils"

const formatLabels = {
  IN_PERSON: "In person",
  VIRTUAL: "Online",
  HYBRID: "Hybrid",
} as const

const dateOptions = {
  weekday: "short",
  month: "short",
  day: "numeric",
  year: "numeric",
} as const

const timeOptions = { hour: "numeric", minute: "2-digit" } as const

function UpcomingEventCard({
  event,
  signedIn,
}: {
  event: PublicEventSummary
  signedIn: boolean
}) {
  const zone = event.timezone_name
  const { day, month } = eventDateParts(event.start_at, zone)
  const multiDay =
    eventDateKey(event.start_at, zone) !== eventDateKey(event.end_at, zone)
  const startDate = formatEventDate(event.start_at, zone, dateOptions)
  const startTime = formatEventDate(event.start_at, zone, timeOptions)
  const endTime = formatEventDate(event.end_at, zone, {
    ...timeOptions,
    timeZoneName: "short",
  })
  const eventPath = `/dashboard/volunteer-events/${encodeURIComponent(event.id)}`
  const href = signedIn
    ? eventPath
    : `/login?${new URLSearchParams({ next: eventPath })}`
  const action = signedIn ? "View event" : "Sign in to participate"

  return (
    <li className="min-w-0">
      <Card className="h-full gap-0 rounded-2xl border border-border py-0 shadow-none ring-0">
        <CardHeader className="gap-4 px-5 pt-5 sm:px-6 sm:pt-6">
          <div className="flex items-start justify-between gap-4">
            <div
              aria-hidden="true"
              className="flex size-15 shrink-0 flex-col items-center justify-center rounded-xl bg-secondary text-secondary-foreground"
            >
              <span className="text-2xl leading-none font-semibold tabular-nums">
                {day}
              </span>
              <span className="mt-1 text-xs leading-none font-medium">
                {month}
              </span>
            </div>
            <Badge variant="outline">
              {formatLabels[event.participation_format]}
            </Badge>
          </div>
          <div className="[overflow-wrap:anywhere]">
            <p className="text-sm text-muted-foreground">
              {event.event_type_name}
            </p>
            <h3 className="mt-1 text-xl leading-snug font-semibold tracking-tight">
              {event.title}
            </h3>
          </div>
        </CardHeader>
        <CardContent className="flex-1 px-5 pt-4 pb-5 sm:px-6">
          <div className="flex items-start gap-2 text-muted-foreground">
            <CalendarDays
              aria-hidden="true"
              className="mt-0.5 size-4 shrink-0"
            />
            <div>
              <p>
                <time dateTime={event.start_at}>{startDate}</time>
                {multiDay && (
                  <>
                    {" – "}
                    <time dateTime={event.end_at}>
                      {formatEventDate(event.end_at, zone, dateOptions)}
                    </time>
                  </>
                )}
              </p>
              <p className="mt-1">
                <time dateTime={event.start_at}>{startTime}</time>
                {" – "}
                <time dateTime={event.end_at}>{endTime}</time>
              </p>
            </div>
          </div>
          <p className="mt-3 flex items-start gap-2 text-muted-foreground">
            <Clock aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
            <span>
              Register by{" "}
              <time dateTime={event.registration_closes_at}>
                {formatEventDate(event.registration_closes_at, zone)}
              </time>
            </span>
          </p>
        </CardContent>
        <CardFooter className="bg-card px-5 py-4 sm:px-6">
          <Button
            variant="outline"
            nativeButton={false}
            render={<Link href={href} prefetch={false} />}
            aria-label={`${action}: ${event.title}`}
            className="w-full justify-between"
          >
            {action}
            <ArrowUpRight data-icon="inline-end" aria-hidden="true" />
          </Button>
        </CardFooter>
      </Card>
    </li>
  )
}

export function UpcomingEventsSection({
  directory = false,
}: {
  directory?: boolean
}) {
  const currentUser = useCurrentUser()
  const signedIn = Boolean(currentUser.data?.id && !currentUser.isError)
  const events = useInfiniteQuery({
    queryKey: ["public-events", "upcoming"],
    queryFn: ({ pageParam, signal }) => listPublicEvents(pageParam, signal),
    initialPageParam: 1,
    getNextPageParam: (last) =>
      last.meta.has_next ? last.meta.page + 1 : undefined,
    retry: false,
  })
  const items = [
    ...new Map(
      events.data?.pages.flatMap((page) =>
        page.data.map((event) => [event.id, event] as const)
      )
    ).values(),
  ].slice(0, directory ? undefined : 3)
  const grid = "mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-3"

  return (
    <section
      id="upcoming-events"
      aria-labelledby="upcoming-events-title"
      className={cn(
        "scroll-mt-24 border-b border-border bg-[#fff7ec] px-4 py-16 text-foreground sm:px-6 sm:py-20 lg:px-8 lg:py-24",
        directory && "bg-[#fffdfa]"
      )}
    >
      <div className="mx-auto w-full max-w-7xl">
        <div
          className={cn(
            "mx-auto max-w-2xl text-center",
            directory && "sr-only"
          )}
        >
          <h2
            id="upcoming-events-title"
            className="text-3xl leading-tight font-semibold tracking-tight sm:text-4xl lg:text-[2.75rem]"
          >
            Upcoming volunteer events
          </h2>
          <p className="mt-4 text-sm leading-7 text-muted-foreground sm:text-base">
            Explore what’s coming up. Sign in to check your eligibility and
            register.
          </p>
        </div>
        {events.isPending ? (
          <div role="status" className={grid}>
            <span className="sr-only">Loading upcoming events</span>
            {[0, 1, 2].map((index) => (
              <Skeleton key={index} className="h-72 rounded-2xl" />
            ))}
          </div>
        ) : items.length ? (
          <>
            <ul className={grid}>
              {items.map((event) => (
                <UpcomingEventCard
                  key={event.id}
                  event={event}
                  signedIn={signedIn}
                />
              ))}
            </ul>
            {directory && events.hasNextPage && (
              <div className="mt-7 flex flex-col items-center gap-2">
                {events.isFetchNextPageError && (
                  <p role="alert" className="text-sm text-muted-foreground">
                    More events could not be loaded.
                  </p>
                )}
                <Button
                  variant="outline"
                  size="lg"
                  loading={events.isFetchingNextPage}
                  onClick={() => void events.fetchNextPage()}
                >
                  {events.isFetchNextPageError
                    ? "Try again"
                    : "Show more events"}
                  <ChevronDown data-icon="inline-end" aria-hidden="true" />
                </Button>
              </div>
            )}
          </>
        ) : (
          <EmptyState
            className="mt-10"
            icon={CalendarDays}
            title={
              events.isError
                ? "Upcoming events are unavailable"
                : "No upcoming events"
            }
            description={
              events.isError
                ? "Try loading the event list again."
                : "Check back for new volunteering opportunities."
            }
            action={
              events.isError && (
                <Button
                  variant="outline"
                  loading={events.isFetching}
                  onClick={() => void events.refetch()}
                >
                  Try again
                </Button>
              )
            }
          />
        )}
        {!directory && (
          <div className="mt-8 flex justify-center">
            <Button
              variant="outline"
              nativeButton={false}
              render={<Link href="/events" />}
            >
              View all events <ArrowUpRight aria-hidden="true" />
            </Button>
          </div>
        )}
      </div>
    </section>
  )
}
