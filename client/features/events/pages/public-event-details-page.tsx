"use client"

import Link from "next/link"
import { useQuery } from "@tanstack/react-query"
import {
  ArrowLeft,
  ArrowRight,
  CalendarDays,
  Clock,
  MapPin,
  Video,
} from "lucide-react"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { EventBannerBackground } from "@/features/events/components/event-banner-background"
import { EventShareButton } from "@/features/events/components/event-share-button"
import {
  eventBannerUrl,
  getPublicEvent,
  type PublicEventDetail,
} from "@/features/events/api/public-events-api"
import { formatEventDate } from "@/features/events/lib/event-time"
import { publicEventPath } from "@/features/events/lib/event-share"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { ApiError } from "@/lib/api/http"

export function PublicEventDetailsPage({
  eventId,
  initialEvent,
}: {
  eventId: string
  initialEvent?: PublicEventDetail
}) {
  const user = useCurrentUser()
  const signedIn = Boolean(user.data?.id && !user.isError)
  const query = useQuery({
    queryKey: ["public-events", "detail", eventId],
    queryFn: ({ signal }) => getPublicEvent(eventId, signal),
    initialData: initialEvent,
    retry: (failureCount, error) =>
      (!(error instanceof ApiError) || ![404, 422].includes(error.status)) &&
      failureCount < 1,
  })
  const event = query.data
  const unavailable =
    query.error instanceof ApiError && [404, 422].includes(query.error.status)
  const dashboardPath = `/dashboard/volunteer-events/${encodeURIComponent(eventId)}`
  const loginPath = `/login?${new URLSearchParams({ next: dashboardPath })}`
  return (
    <main className="mx-auto w-full max-w-5xl space-y-5 px-4 pt-8 pb-16 sm:px-6 sm:pt-12">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Button
          variant="outline"
          nativeButton={false}
          render={<Link href="/events" />}
        >
          <ArrowLeft /> Back to events
        </Button>
        {event && !query.isError && (
          <EventShareButton
            path={publicEventPath(event.id)}
            title={event.title}
          />
        )}
      </div>
      {query.isPending ? (
        <div
          role="status"
          aria-label="Loading event details"
          className="space-y-4"
        >
          <Skeleton className="h-48 sm:h-64" />
          <Skeleton className="h-32" />
        </div>
      ) : query.isError || !event ? (
        <Card>
          <CardContent className="space-y-3">
            <h1 className="text-xl font-semibold">
              {unavailable ? "Event unavailable" : "Could not load event"}
            </h1>
            <p className="text-sm text-muted-foreground">
              {unavailable
                ? "This event may have ended or is no longer publicly listed."
                : "Try again to load the event details."}
            </p>
            {!unavailable && (
              <Button variant="outline" onClick={() => void query.refetch()}>
                Try again
              </Button>
            )}
          </CardContent>
        </Card>
      ) : (
        <>
          <div className="relative h-44 overflow-hidden rounded-xl border sm:h-64">
            <EventBannerBackground
              imageUrl={eventBannerUrl(event.banner_url)}
              theme={event.banner_theme}
              seed={event.title}
            />
          </div>
          <header className="space-y-3 py-1 [overflow-wrap:anywhere]">
            <div className="flex flex-wrap gap-2">
              <Badge variant="secondary">{event.event_type_name}</Badge>
              <Badge variant="outline">
                {event.participation_format === "VIRTUAL"
                  ? "Online"
                  : event.participation_format === "HYBRID"
                    ? "Hybrid"
                    : "In person"}
              </Badge>
            </div>
            <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">
              {event.title}
            </h1>
          </header>
          <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_20rem]">
            <div className="space-y-5">
              <Card>
                <CardHeader>
                  <CardTitle>When and where</CardTitle>
                </CardHeader>
                <CardContent className="grid gap-4 text-sm">
                  <div className="flex gap-3">
                    <CalendarDays
                      aria-hidden="true"
                      className="mt-0.5 size-4 shrink-0 text-muted-foreground"
                    />
                    <div>
                      <time dateTime={event.start_at}>
                        {formatEventDate(event.start_at, event.timezone_name)}
                      </time>
                      <p className="text-muted-foreground">
                        Ends{" "}
                        <time dateTime={event.end_at}>
                          {formatEventDate(event.end_at, event.timezone_name)}
                        </time>
                      </p>
                    </div>
                  </div>
                  {event.participation_format !== "VIRTUAL" &&
                    event.venue_name && (
                      <div className="flex gap-3 [overflow-wrap:anywhere]">
                        <MapPin
                          aria-hidden="true"
                          className="mt-0.5 size-4 shrink-0 text-muted-foreground"
                        />
                        <p>{event.venue_name}</p>
                      </div>
                    )}
                  {event.participation_format !== "IN_PERSON" && (
                    <div className="flex gap-3">
                      <Video
                        aria-hidden="true"
                        className="mt-0.5 size-4 shrink-0 text-muted-foreground"
                      />
                      <p>Online participation available</p>
                    </div>
                  )}
                </CardContent>
              </Card>
              {event.description && (
                <Card>
                  <CardHeader>
                    <CardTitle>About this event</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <p className="text-sm leading-relaxed [overflow-wrap:anywhere] whitespace-pre-line">
                      {event.description}
                    </p>
                  </CardContent>
                </Card>
              )}
            </div>
            {/* The sign-in action leads on narrow screens. */}
            <Card className="max-lg:order-first lg:sticky lg:top-24">
              <CardHeader>
                <CardTitle>
                  {event.registration_open
                    ? "Join this event"
                    : "Registration closed"}
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-4 text-sm">
                <div className="flex gap-3">
                  <Clock
                    aria-hidden="true"
                    className="mt-0.5 size-4 shrink-0 text-muted-foreground"
                  />
                  <p>
                    <span className="block text-muted-foreground">
                      {event.registration_open
                        ? "Registration closes"
                        : "Registration closed on"}
                    </span>
                    <time dateTime={event.registration_closes_at}>
                      {formatEventDate(
                        event.registration_closes_at,
                        event.timezone_name
                      )}
                    </time>
                  </p>
                </div>
                {(event.min_age !== null || event.max_age !== null) && (
                  <p>
                    {event.min_age !== null && event.max_age !== null
                      ? `Ages ${event.min_age}–${event.max_age}`
                      : event.min_age !== null
                        ? `Ages ${event.min_age} and up`
                        : `Ages ${event.max_age} and under`}
                  </p>
                )}
                {event.registration_open && (
                  <p className="text-muted-foreground">
                    {signedIn
                      ? "Open the event in your dashboard to check your eligibility and register."
                      : "Sign in to check your eligibility and register. You’ll return to this event after signing in."}
                  </p>
                )}
                {(event.registration_open || signedIn) && (
                  <Button
                    className="w-full"
                    nativeButton={false}
                    render={
                      <Link
                        href={signedIn ? dashboardPath : loginPath}
                        prefetch={false}
                      />
                    }
                  >
                    {signedIn ? "Open in dashboard" : "Sign in to participate"}{" "}
                    <ArrowRight />
                  </Button>
                )}
              </CardContent>
            </Card>
          </div>
        </>
      )}
    </main>
  )
}
