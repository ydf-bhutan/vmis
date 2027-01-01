"use client"

import Link from "next/link"
import {
  ArrowRight,
  ArrowUpRight,
  CalendarDays,
  ClipboardList,
  Compass,
  History,
  Megaphone,
  Trophy,
  type LucideIcon,
} from "lucide-react"
import { useState, type ReactNode } from "react"
import { BannerPattern } from "@/components/banner-pattern"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { isTransientApiError } from "@/lib/api/http"
import { Progress } from "@/components/ui/progress"
import { Badge } from "@/components/ui/badge"
import { StatusBadge } from "@/components/ui/status-badge"
import { useAnnouncementFeed } from "@/features/announcements/hooks/use-announcements"
import { formatAnnouncementDate } from "@/features/announcements/lib/format"
import { useApplications } from "@/features/coordinators/hooks/use-coordinators"
import {
  useEventSummary,
  useEvents,
  useMyEventParticipation,
  useMyEventParticipationSummary,
  useVolunteerOpportunities,
} from "@/features/events/hooks/use-events"
import { formatEventDate } from "@/features/events/lib/event-time"
import { useMemberships } from "@/features/organization-memberships/hooks/use-memberships"
import { useOrganizationRequests } from "@/features/organization-requests/hooks/use-organization-requests"
import { useConsents } from "@/features/volunteer-consents/hooks/use-volunteer-consents"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useMyServiceHours } from "@/features/service-hours/hooks"
import type { PaginationMeta } from "@/lib/api/types"

export function DashboardLink({
  href,
  children,
}: {
  href: string
  children: ReactNode
}) {
  return (
    <Button
      variant="ghost"
      size="sm"
      nativeButton={false}
      role="link"
      className="-mr-2 text-muted-foreground hover:text-foreground"
      render={<Link href={href} />}
    >
      {children}
      <ArrowRight aria-hidden="true" />
    </Button>
  )
}

/**
 * The dashboard's one card style: a quiet header row (icon, title, optional
 * description and action) over its content.
 */
export function DashboardPanel({
  title,
  icon: Icon,
  description,
  action,
  children,
}: {
  title: string
  icon: LucideIcon
  description?: string
  action?: ReactNode
  children: ReactNode
}) {
  return (
    <Card className="min-w-0 gap-4 py-5">
      <CardHeader className="flex flex-wrap items-start justify-between gap-x-3 gap-y-1 px-5">
        <div className="min-w-0">
          <CardTitle>
            <h2 className="flex items-center gap-2 text-base font-semibold">
              <Icon
                className="size-4 text-muted-foreground"
                aria-hidden="true"
              />
              {title}
            </h2>
          </CardTitle>
          {description && (
            <p className="mt-1 text-sm text-muted-foreground">{description}</p>
          )}
        </div>
        {action && (
          <div className="flex shrink-0 items-center gap-2">{action}</div>
        )}
      </CardHeader>
      <CardContent className="px-5">{children}</CardContent>
    </Card>
  )
}

type QueryStatus = {
  isPending: boolean
  isError: boolean
  data?: unknown
  error?: unknown
  refetch: () => Promise<unknown>
}

export function DashboardData({
  query,
  children,
  pendingContent,
}: {
  query: QueryStatus
  children: ReactNode
  pendingContent?: ReactNode
}) {
  if (query.isError)
    return (
      <>
        {query.data && isTransientApiError(query.error) ? children : null}
        <div
          className="flex flex-wrap items-center gap-2 text-muted-foreground"
          role="alert"
        >
          Could not update this information.
          <Button
            variant="outline"
            size="sm"
            onClick={() => void query.refetch()}
          >
            Try again
          </Button>
        </div>
      </>
    )
  if (query.isPending)
    return (
      <div aria-busy="true" aria-label="Loading dashboard data">
        {pendingContent ?? <Skeleton className="h-16 w-full" />}
      </div>
    )
  return children
}

function Metrics({ items }: { items: { label: string; value: number }[] }) {
  return (
    <dl className="grid grid-cols-2 gap-2">
      {items.map(({ label, value }) => (
        <div
          key={label}
          className="flex flex-col-reverse justify-end gap-1 rounded-lg border p-3"
        >
          <dt className="text-xs text-muted-foreground">{label}</dt>
          <dd className="text-2xl font-semibold tabular-nums">
            {value.toLocaleString()}
          </dd>
        </div>
      ))}
    </dl>
  )
}

export function ManagedEvents() {
  const query = useEventSummary()
  const data = query.data
  const stats = [
    { label: "Open events", value: data?.open },
    { label: "Events awaiting approval", value: data?.awaiting_approval },
    {
      label: "Attendance records to review",
      value: data?.attendance_to_review,
    },
  ]
  const cards = (
    <dl className="grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-4">
      {stats.map(({ label, value }) => (
        <Card key={label} className="relative min-w-0">
          <BannerPattern variant="corner" />
          <CardContent className="relative">
            <dt className="text-sm text-muted-foreground">{label}</dt>
            <dd className="mt-2 grid min-h-8 items-center text-2xl font-semibold tabular-nums">
              {value === undefined ? (
                <Skeleton className="h-6 w-12" />
              ) : (
                value.toLocaleString()
              )}
            </dd>
          </CardContent>
        </Card>
      ))}
    </dl>
  )
  return (
    <section
      className="min-w-0 space-y-4"
      aria-labelledby="event-operations-heading"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2
          id="event-operations-heading"
          className="flex items-center gap-2 font-semibold"
        >
          <CalendarDays
            className="size-4 text-muted-foreground"
            aria-hidden="true"
          />
          Event operations
        </h2>
        <DashboardLink href="/dashboard/events">Manage events</DashboardLink>
      </div>
      <DashboardData query={query} pendingContent={cards}>
        {cards}
      </DashboardData>
    </section>
  )
}

export function UpcomingManagedEvents() {
  const [startAt] = useState(() => new Date().toISOString())
  const query = useEvents({
    page: 1,
    page_size: 3,
    status: "OPEN",
    sort_by: "start_at",
    sort_order: "asc",
    start_at_from: startAt,
  })
  return (
    <DashboardPanel title="Upcoming managed events" icon={CalendarDays}>
      <DashboardData query={query}>
        {query.data?.data.length ? (
          <ul className="divide-y">
            {query.data.data.map((event) => (
              <li key={event.id} className="py-2.5 first:pt-0 last:pb-0">
                <Link
                  href={`/dashboard/events/${event.id}`}
                  className="font-medium break-words hover:text-primary-text"
                >
                  {event.title}
                </Link>
                <p className="mt-1 text-xs text-muted-foreground">
                  {formatEventDate(event.start_at, event.timezone_name)}
                </p>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-muted-foreground">
            No upcoming open events in your scope.
          </p>
        )}
      </DashboardData>
    </DashboardPanel>
  )
}

const pending = { status: "PENDING", page: 1, page_size: 1 }

function ReviewRow({
  label,
  href,
  query,
}: {
  label: string
  href: string
  query: QueryStatus & { data?: { meta: PaginationMeta } }
}) {
  return (
    <li className="flex flex-wrap items-center justify-between gap-2 py-2.5 first:pt-0 last:pb-0">
      <Link
        href={href}
        className="inline-flex items-center gap-2 font-medium underline-offset-4 hover:text-primary-text"
      >
        {label}
        <ArrowUpRight
          className="size-3.5 text-muted-foreground"
          aria-hidden="true"
        />
      </Link>
      {query.isError ? (
        <Button
          variant="outline"
          size="sm"
          aria-label={`Retry ${label}`}
          onClick={() => void query.refetch()}
        >
          Retry
        </Button>
      ) : (
        <span className="text-sm text-muted-foreground tabular-nums">
          {query.data?.meta.total_items == null
            ? "Count unavailable"
            : `${query.data.meta.total_items.toLocaleString()} pending`}
        </span>
      )}
    </li>
  )
}

export function ReviewQueues({
  membershipReview,
  organizationReview,
  membershipPolicyPending,
}: {
  membershipReview: boolean
  organizationReview: boolean
  membershipPolicyPending: boolean
}) {
  const { can } = usePermissions()
  const applications = can("coordinators.applications.read_all")
  const organizations = organizationReview
  const canReviewMemberships = can("organizations.memberships.read_scoped")
  const memberships = membershipReview && canReviewMemberships
  const globalConsent = can("volunteers.consents.read_all")
  const consents = globalConsent || can("volunteers.consents.read_scoped")
  const applicationsQuery = useApplications(
    { review_status: "PENDING", page: 1, page_size: 1 },
    applications
  )
  const organizationsQuery = useOrganizationRequests(pending, organizations)
  const membershipsQuery = useMemberships(pending, memberships)
  const consentsQuery = useConsents(
    globalConsent ? "admin" : "coordinator",
    pending,
    consents
  )
  const queues = [
    {
      enabled: applications,
      label: "Coordinator Applications",
      href: "/dashboard/coordinator-applications",
      query: applicationsQuery,
    },
    {
      enabled: organizations,
      label: "Organization / Institution Requests",
      href: "/dashboard/organization-requests",
      query: organizationsQuery,
    },
    {
      enabled: memberships,
      label: "Membership Requests",
      href: "/dashboard/organization-memberships",
      query: membershipsQuery,
    },
    {
      enabled: consents,
      label: "Consent Verification",
      href: "/dashboard/volunteer-consents",
      query: consentsQuery,
    },
  ].filter(({ enabled }) => enabled)

  if (
    !queues.length ||
    (membershipPolicyPending && canReviewMemberships) ||
    queues.some(({ query }) => query.isPending)
  )
    return null

  const visibleQueues = queues.filter(
    ({ query }) => query.isError || (query.data?.meta.total_items ?? 0) > 0
  )

  return (
    <DashboardPanel title="Pending reviews" icon={ClipboardList}>
      {visibleQueues.length ? (
        <ul className="divide-y">
          {visibleQueues.map(({ label, href, query }) => (
            <ReviewRow key={href} label={label} href={href} query={query} />
          ))}
        </ul>
      ) : (
        <p className="text-sm text-muted-foreground">
          You’re caught up on these reviews.
        </p>
      )}
    </DashboardPanel>
  )
}

export function UpcomingParticipation() {
  const schedule = useMyEventParticipation("UPCOMING", "", 1, 3)
  const summary = useMyEventParticipationSummary()
  const events = [...(schedule.data?.data ?? [])].sort(
    (a, b) =>
      Number(a.registration_status === "WAITLISTED") -
      Number(b.registration_status === "WAITLISTED")
  )
  const attendance = summary.data?.data.attendance_days_awaiting_confirmation

  return (
    <DashboardPanel
      title="Your upcoming events"
      icon={CalendarDays}
      action={
        <DashboardLink href="/dashboard/my-participation">
          My participation
        </DashboardLink>
      }
    >
      <DashboardData query={schedule}>
        {events.length ? (
          <>
            <ul className="divide-y">
              {events.map((event) => (
                <li
                  key={event.event_id}
                  className="py-2.5 first:pt-0 last:pb-0"
                >
                  <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                    <Link
                      className="font-medium break-words underline-offset-4 hover:text-primary-text"
                      href={`/dashboard/volunteer-events/${event.event_id}`}
                    >
                      {event.event_title}
                    </Link>
                    <StatusBadge>
                      {event.registration_status === "WAITLISTED"
                        ? "Waitlisted"
                        : "Registered"}
                    </StatusBadge>
                  </div>
                  <p className="mt-1 text-xs text-muted-foreground">
                    {formatEventDate(event.event_start_at, event.timezone_name)}
                  </p>
                  {event.venue_name && (
                    <div
                      className="mt-1 min-w-0 text-xs break-words text-muted-foreground [&_a]:text-primary [&_a]:underline [&_ol]:list-decimal [&_ol]:pl-5 [&_ul]:list-disc [&_ul]:pl-5"
                      dangerouslySetInnerHTML={{ __html: event.venue_name }}
                    />
                  )}
                </li>
              ))}
            </ul>
            {events.every(
              ({ registration_status }) => registration_status === "WAITLISTED"
            ) && (
              <div className="mt-3">
                <DashboardLink href="/dashboard/volunteer-events">
                  Discover events
                </DashboardLink>
              </div>
            )}
          </>
        ) : (
          <div className="space-y-2">
            <p className="text-muted-foreground">
              You have no upcoming registrations.
            </p>
            <DashboardLink href="/dashboard/volunteer-events">
              Discover events
            </DashboardLink>
          </div>
        )}
      </DashboardData>
      {!summary.isError && attendance != null && attendance > 0 && (
        <p className="mt-3 border-t pt-3 text-sm text-muted-foreground">
          {attendance} attendance{" "}
          {attendance === 1 ? "day awaits" : "days await"} confirmation.
        </p>
      )}
    </DashboardPanel>
  )
}

export function ServiceHours() {
  const query = useMyServiceHours()
  const data = query.data
  const milestone = data?.milestones.find(
    (item) => Number(item.remaining_hours) > 0
  )
  return (
    <DashboardPanel
      title="Service hours"
      icon={Trophy}
      action={
        <DashboardLink href="/dashboard/volunteer-progress">
          View progress
        </DashboardLink>
      }
    >
      <DashboardData query={query}>
        {data && (
          <Metrics
            items={[
              {
                label: "Verified participation hours",
                value: Number(data.verified_hours),
              },
              ...(data.coordinator_hours === undefined
                ? []
                : [
                    {
                      label: "Verified coordinator hours",
                      value: Number(data.coordinator_hours),
                    },
                    {
                      label: "Combined verified hours",
                      value: Number(data.combined_hours ?? data.verified_hours),
                    },
                  ]),
              {
                label: "Participation hours pending review",
                value: Number(data.pending_hours),
              },
            ]}
          />
        )}
        {milestone && (
          <div className="mt-4 space-y-2 border-t pt-4">
            <div className="flex flex-wrap items-baseline justify-between gap-1">
              <p className="font-medium">{milestone.name}</p>
              <p className="text-xs text-muted-foreground">
                {Number(milestone.remaining_hours).toLocaleString()} more hours
                to reach this milestone
              </p>
            </div>
            <Progress
              aria-label={`Progress toward ${milestone.name}`}
              value={Number(milestone.progress_percent)}
            />
          </div>
        )}
      </DashboardData>
    </DashboardPanel>
  )
}

export function VolunteerOpportunities() {
  const [now] = useState(() => Date.now())
  const query = useVolunteerOpportunities("ALL", "")
  const events = (query.data?.pages[0]?.data ?? [])
    .filter(
      (event) =>
        event.status === "OPEN" &&
        event.audience_matches &&
        !event.current_user_registered &&
        !event.current_user_waitlisted &&
        (!event.registration_closes_at ||
          Date.parse(event.registration_closes_at) >= now)
    )
    .slice(0, 3)

  return (
    <DashboardPanel
      title="Open volunteer opportunities"
      icon={Compass}
      action={
        <DashboardLink href="/dashboard/volunteer-events">
          Explore events
        </DashboardLink>
      }
    >
      <DashboardData query={query}>
        {events.length ? (
          <ul className="divide-y">
            {events.map((event) => (
              <li key={event.id} className="py-3 first:pt-0 last:pb-0">
                <p className="text-xs text-muted-foreground">
                  {event.event_type_name}
                </p>
                <Link
                  href={`/dashboard/volunteer-events/${event.id}`}
                  className="mt-0.5 block font-medium underline-offset-4 hover:text-primary-text"
                >
                  {event.title}
                </Link>
                <p className="mt-1 text-xs text-muted-foreground">
                  {formatEventDate(event.start_at, event.timezone_name)}
                </p>
                {event.venue_name && (
                  <div
                    className="mt-1 min-w-0 text-xs break-words text-muted-foreground [&_a]:text-primary [&_a]:underline [&_ol]:list-decimal [&_ol]:pl-5 [&_ul]:list-disc [&_ul]:pl-5"
                    dangerouslySetInnerHTML={{ __html: event.venue_name }}
                  />
                )}
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-muted-foreground">
            No open opportunities to highlight right now.
          </p>
        )}
      </DashboardData>
    </DashboardPanel>
  )
}

export function RecentParticipation() {
  const query = useMyEventParticipation("COMPLETED", "", 1, 3)
  const events = query.data?.data ?? []
  if (query.isError || !events.length) return null

  return (
    <DashboardPanel title="Recent participation" icon={History}>
      <ul className="divide-y">
        {events.map((event) => (
          <li key={event.event_id} className="py-2.5 first:pt-0 last:pb-0">
            <Link
              href={`/dashboard/volunteer-events/${event.event_id}`}
              className="font-medium underline-offset-4 hover:text-primary-text"
            >
              {event.event_title}
            </Link>
            <p className="mt-1 text-xs text-muted-foreground">
              {formatEventDate(event.event_start_at, event.timezone_name)}
            </p>
          </li>
        ))}
      </ul>
    </DashboardPanel>
  )
}

/**
 * Pinned announcements, then the latest ones, for this account. Nothing
 * renders until there is something to read, so the card never flashes in and
 * out on load.
 */
export function LatestAnnouncements() {
  const query = useAnnouncementFeed()
  const items = [
    ...(query.data?.pinned ?? []),
    ...(query.data?.recent ?? []),
  ].slice(0, 3)
  const unread = query.data?.unread_count ?? 0
  if (!items.length) return null

  return (
    <DashboardPanel
      title="Announcements"
      icon={Megaphone}
      action={
        <>
          {unread > 0 && (
            <span className="text-sm text-muted-foreground tabular-nums">
              {unread} unread
            </span>
          )}
          <DashboardLink href="/dashboard/announcements">
            View all
          </DashboardLink>
        </>
      }
    >
      <ul className="-mx-5 divide-y border-t">
        {items.map((item) => (
          <li key={item.id}>
            <Link
              href={`/dashboard/announcements/${item.id}`}
              className="group flex min-w-0 gap-4 px-5 py-3.5 transition-colors hover:bg-muted/40 focus-visible:bg-muted/40"
            >
              <div className="min-w-0 flex-1">
                <div className="flex min-w-0 flex-wrap items-center gap-2">
                  <span
                    className={
                      "min-w-0 [overflow-wrap:anywhere] group-hover:underline group-hover:underline-offset-4 " +
                      (item.is_unread ? "font-semibold" : "font-medium")
                    }
                  >
                    {item.title}
                  </span>
                  {item.is_pinned && <Badge variant="outline">Pinned</Badge>}
                  {item.is_unread && <StatusBadge>New</StatusBadge>}
                </div>
                {item.excerpt && (
                  <p className="mt-1 line-clamp-1 text-sm text-muted-foreground">
                    {item.excerpt}
                  </p>
                )}
              </div>
              <time
                dateTime={item.publish_at ?? undefined}
                className="shrink-0 pt-0.5 text-xs text-muted-foreground tabular-nums"
              >
                {formatAnnouncementDate(item.publish_at)}
              </time>
            </Link>
          </li>
        ))}
      </ul>
    </DashboardPanel>
  )
}
