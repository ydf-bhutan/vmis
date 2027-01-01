"use client"

import { BannerPattern } from "@/components/banner-pattern"
import Link from "next/link"
import { Bar, BarChart, CartesianGrid, XAxis, YAxis } from "recharts"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import {
  ChartContainer,
  ChartTooltip,
  ChartTooltipContent,
} from "@/components/ui/chart"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import { StatusBadge } from "@/components/ui/status-badge"
import { SortableTableHead } from "@/components/ui/table-sort"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import {
  turnoutRate,
  type ProgrammeAnalytics,
  type ProgrammeEvent,
  type EventOrder,
} from "../programme-api"

export const programmePageSize = 12
const dateFormatter = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "UTC",
})
const monthFormatter = new Intl.DateTimeFormat("en-GB", {
  month: "short",
  year: "2-digit",
  timeZone: "UTC",
})
export function programmeDate(value: string) {
  return dateFormatter.format(new Date(value))
}

function EventRow({ event }: { event: ProgrammeEvent }) {
  const ended = event.status === "COMPLETED"
  const unmarked =
    event.confirmed - event.present - event.absent - event.pending_review
  return (
    <TableRow>
      <TableCell mobile="title" className="min-w-44 whitespace-normal">
        {event.event_href ? (
          <Link className="font-medium hover:underline" href={event.event_href}>
            {event.title}
          </Link>
        ) : (
          <span>{event.title}</span>
        )}
        <p className="mt-1 text-xs text-muted-foreground">
          {programmeDate(event.day)}
        </p>
      </TableCell>
      <TableCell mobile="status">
        <StatusBadge className="capitalize">
          {event.status.toLowerCase().replaceAll("_", " ")}
        </StatusBadge>
      </TableCell>
      <TableCell mobileLabel="Demand">
        <p>
          {event.confirmed}
          {event.capacity === null ? "" : ` / ${event.capacity}`} confirmed
        </p>
        <p className="text-xs text-muted-foreground">
          {event.waitlisted} waitlisted
          {event.capacity === null ? " · No capacity set" : ""}
        </p>
      </TableCell>
      <TableCell mobileLabel="Attendance">
        {ended ? (
          <>
            <p>
              {turnoutRate(event)} · {event.present} of{" "}
              {event.present + event.absent} marked
            </p>
            <p className="text-xs text-muted-foreground">
              {event.pending_review} in review · {unmarked} unmarked
            </p>
          </>
        ) : (
          "—"
        )}
        {ended && event.attendance_href && (
          <Link
            className="text-xs underline underline-offset-2"
            href={event.attendance_href}
          >
            View attendance
          </Link>
        )}
      </TableCell>
      <TableCell mobileLabel="Feedback">
        {event.feedback_responses === null ? (
          "—"
        ) : (
          <>
            <p>
              {event.rating === null
                ? "No overall rating"
                : `${event.rating.toFixed(1)} / 5 · ${event.rating_responses} ratings`}
            </p>
            <p className="text-xs text-muted-foreground">
              {event.feedback_responses} responses
            </p>
            {event.event_href && event.feedback_responses > 0 && (
              <Link
                className="text-xs underline underline-offset-2"
                href={`${event.event_href}?tab=feedback`}
              >
                View feedback
              </Link>
            )}
            {event.feedback_excerpt && (
              <details className="mt-1 max-w-56 text-xs whitespace-normal">
                <summary className="cursor-pointer">Written response</summary>
                <p className="mt-1 break-words text-muted-foreground">
                  {event.feedback_excerpt}
                </p>
              </details>
            )}
          </>
        )}
      </TableCell>
    </TableRow>
  )
}

export function ProgrammeAnalyticsPanel({
  data,
  page,
  onPage,
  order,
  onOrder,
  dateFrom,
  dateTo,
}: {
  data: ProgrammeAnalytics
  page: number
  onPage: (page: number) => void
  order: EventOrder
  onOrder: (order: EventOrder) => void
  dateFrom: string
  dateTo: string
}) {
  const isAdmin = data.role === "ADMIN"
  const district = data.role === "DZONGKHAG_COORDINATOR"
  const metrics = [
    ["Completed events", data.completed_events.toLocaleString()],
    [
      isAdmin && data.active_volunteers !== null
        ? "Active volunteers"
        : "Unique volunteers who attended",
      (data.active_volunteers ?? data.unique_volunteers).toLocaleString(),
    ],
    ["Attendance rate", turnoutRate(data)],
    ["Verified volunteer hours", data.verified_hours.toLocaleString()],
  ]
  if (data.new_volunteers !== null)
    metrics.push([
      "New volunteer registrations",
      data.new_volunteers.toLocaleString(),
    ])
  if (district)
    metrics.push([
      "Organizations / Institutions with activity",
      data.comparison
        .filter((owner) => owner.events > 0)
        .length.toLocaleString(),
    ])
  return (
    <div className="space-y-6">
      <section aria-label="Reporting totals" className="space-y-2">
        <p className="text-sm text-muted-foreground">
          {programmeDate(dateFrom)} – {programmeDate(dateTo)}
        </p>
        <div className="grid grid-cols-2 gap-3 xl:grid-cols-5">
          {metrics.map(([label, value]) => (
            <Card key={label} className="relative">
              <BannerPattern variant="part" />
              <CardContent className="relative space-y-2">
                <p className="text-sm text-muted-foreground">{label}</p>
                <p className="text-2xl font-semibold tabular-nums">{value}</p>
                {label === "Attendance rate" && (
                  <p className="text-xs text-muted-foreground">
                    {data.present} present of {data.present + data.absent}{" "}
                    marked
                  </p>
                )}
                {label === "Active volunteers" && (
                  <p className="text-xs text-muted-foreground">
                    Current total across VMIS
                  </p>
                )}
              </CardContent>
            </Card>
          ))}
        </div>
      </section>
      <Card>
        <CardHeader>
          <CardTitle>Monthly attendance</CardTitle>
          <CardDescription>
            Verified attendances at completed events. A volunteer can attend
            more than one event.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {data.completed_events ? (
            <ChartContainer
              className="h-56 w-full"
              config={{
                attendance: {
                  label: "Verified attendance",
                  color: "var(--chart-1)",
                },
              }}
            >
              <BarChart data={data.trend} accessibilityLayer>
                <CartesianGrid vertical={false} />
                <XAxis
                  dataKey="month"
                  tickFormatter={(value: string) =>
                    monthFormatter.format(new Date(value))
                  }
                  tickMargin={8}
                />
                <YAxis allowDecimals={false} width={44} />
                <ChartTooltip
                  content={
                    <ChartTooltipContent
                      labelFormatter={(value) =>
                        monthFormatter.format(new Date(value))
                      }
                    />
                  }
                />
                <Bar
                  dataKey="attendance"
                  fill="var(--color-attendance)"
                  radius={[4, 4, 0, 0]}
                  maxBarSize={56}
                  isAnimationActive={false}
                />
              </BarChart>
            </ChartContainer>
          ) : (
            <p className="text-sm text-muted-foreground">
              No completed events in this period.
            </p>
          )}
        </CardContent>
      </Card>
      {(data.pending_review > 0 || data.submissions) && (
        <section
          className="flex flex-wrap items-center gap-x-5 gap-y-2 border-y py-3 text-sm"
          aria-label="Follow-up"
        >
          {data.pending_review > 0 && (
            <p>{data.pending_review} attendance records awaiting review</p>
          )}
          {data.submissions && (
            <Link
              className="font-medium underline underline-offset-4"
              href={data.submissions.href}
            >
              {data.submissions.label} ({data.submissions.count})
            </Link>
          )}
        </section>
      )}
      {data.comparison.length > 0 && <Comparison data={data} />}
      <section className="space-y-3">
        <h2 className="text-base font-semibold">Event performance</h2>
        <p className="text-sm text-muted-foreground">
          Attendance rates use resolved present and absent records. Unmarked
          records and records awaiting review are shown separately.
        </p>
        {data.events.length ? (
          <div className="rounded-xl border bg-card">
            <Table responsive>
              <TableHeader>
                <TableRow>
                  <SortableTableHead
                    label="Event"
                    direction={order === "recent" ? "desc" : undefined}
                    actionLabel="Sort by most recent event"
                    onSort={() => onOrder("recent")}
                  />
                  <TableHead>Status</TableHead>
                  <SortableTableHead
                    label="Demand"
                    direction={order === "demand" ? "desc" : undefined}
                    aria-sort={order === "demand" ? "other" : undefined}
                    actionLabel="Sort by demand and turnout"
                    onSort={() => onOrder("demand")}
                  />
                  <SortableTableHead
                    label="Attendance"
                    direction={order === "review" ? "desc" : undefined}
                    actionLabel="Sort by attendance awaiting review"
                    onSort={() => onOrder("review")}
                  />
                  <TableHead>Feedback</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {data.events.map((event) => (
                  <EventRow key={event.id} event={event} />
                ))}
              </TableBody>
            </Table>
            <DataTablePagination
              page={page}
              pageSize={programmePageSize}
              totalItems={data.total_events}
              onPageChange={onPage}
            />
          </div>
        ) : (
          <p className="rounded-xl border bg-card p-4 text-sm text-muted-foreground">
            No events match the selected filters.
          </p>
        )}
      </section>
    </div>
  )
}

function Comparison({ data }: { data: ProgrammeAnalytics }) {
  return (
    <section className="space-y-3">
      <h2 className="text-base font-semibold">
        {data.role === "ADMIN"
          ? "Dzongkhag comparison"
          : "Organization / Institution comparison"}
      </h2>
      <p className="text-sm text-muted-foreground">
        Shared events can appear in more than one row.
      </p>
      <div className="rounded-xl border bg-card">
        <Table responsive>
          <TableHeader>
            <TableRow>
              <TableHead>Reporting area</TableHead>
              <TableHead>Completed events</TableHead>
              <TableHead>Verified attendance</TableHead>
              <TableHead>Attendance rate</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {data.comparison.slice(0, 8).map((item) => (
              <TableRow key={item.id}>
                <TableCell mobile="title" className="whitespace-normal">
                  {item.label}
                </TableCell>
                <TableCell mobileLabel="Completed events">
                  {item.events || "No completed events"}
                </TableCell>
                <TableCell mobileLabel="Verified attendance">
                  {item.present}
                </TableCell>
                <TableCell mobileLabel="Attendance rate">
                  {turnoutRate(item)}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
        {data.comparison.length > 8 && (
          <details className="border-t p-3 text-sm">
            <summary className="cursor-pointer font-medium">
              Show {data.comparison.length - 8} more
            </summary>
            <ul className="mt-2 space-y-2">
              {data.comparison.slice(8).map((item) => (
                <li key={item.id}>
                  {item.label} · {item.events} completed · {item.present}{" "}
                  attendances · {turnoutRate(item)}
                </li>
              ))}
            </ul>
          </details>
        )}
      </div>
    </section>
  )
}
