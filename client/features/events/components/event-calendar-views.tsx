"use client"

import "temporal-polyfill/global"

import type { CSSProperties } from "react"
import Link from "next/link"
import { CalendarDays } from "lucide-react"
import { cn } from "cn"

import { EmptyState } from "@/components/empty-state"
import { StatusBadge } from "@/components/ui/status-badge"
import type { EventRecord, EventStatus } from "@/features/events/api/events-api"

export const statusLabels: Record<EventStatus, string> = {
  DRAFT: "Draft",
  PENDING_APPROVAL: "Awaiting approval",
  OPEN: "Open",
  FULL: "Full",
  REJECTED: "Rejected",
  COMPLETED: "Completed",
  CANCELLED: "Cancelled",
  ARCHIVED: "Finalized",
}

const inactiveStatuses = new Set<EventStatus>([
  "CANCELLED",
  "REJECTED",
  "ARCHIVED",
])

export function isInactive(status: EventStatus) {
  return inactiveStatuses.has(status)
}

export type CalendarEntry = {
  record: EventRecord
  venue: string
  start: Temporal.ZonedDateTime
  end: Temporal.ZonedDateTime
}

export function clock(value: Temporal.ZonedDateTime) {
  return value.toPlainTime().toString().slice(0, 5)
}

/** The last calendar day an event occupies; an end at midnight belongs to the day before. */
export function lastDay({ start, end }: Pick<CalendarEntry, "start" | "end">) {
  if (Temporal.ZonedDateTime.compare(end, start) <= 0)
    return start.toPlainDate()
  return end.subtract({ nanoseconds: 1 }).toPlainDate()
}

function shortDate(date: Temporal.PlainDate) {
  return date.toLocaleString("en-GB", { day: "numeric", month: "short" })
}

export function dateRangeLabel(entry: CalendarEntry) {
  const first = entry.start.toPlainDate()
  const last = lastDay(entry)
  if (first.equals(last))
    return `${shortDate(first)}, ${clock(entry.start)}–${clock(entry.end)}`
  return `${shortDate(first)} ${clock(entry.start)} – ${shortDate(last)} ${clock(entry.end)}`
}

function eventHref(id: string) {
  return `/dashboard/events/${encodeURIComponent(id)}`
}

function monthBounds(month: Temporal.PlainDate, timezone: string) {
  const first = month.with({ day: 1 })
  return {
    first,
    start: first.toZonedDateTime(timezone),
    end: first.add({ months: 1 }).toZonedDateTime(timezone),
  }
}

function overlaps(
  entry: CalendarEntry,
  start: Temporal.ZonedDateTime,
  end: Temporal.ZonedDateTime
) {
  return (
    Temporal.ZonedDateTime.compare(entry.start, end) < 0 &&
    Temporal.ZonedDateTime.compare(entry.end, start) > 0
  )
}

function NoEvents({ filtered }: { filtered: boolean }) {
  return (
    <EmptyState
      icon={CalendarDays}
      title={filtered ? "No matching events" : "No events this month"}
      description={
        filtered
          ? "Try a different search or status."
          : "Events scheduled for this month will appear here."
      }
    />
  )
}

/**
 * Gantt-style month view: one row per event, so overlapping and multi-day
 * events are easy to compare.
 */
export function EventTimeline({
  entries,
  month,
  today,
  timezone,
  filtered,
}: {
  entries: CalendarEntry[]
  month: Temporal.PlainDate
  today: Temporal.PlainDate
  timezone: string
  filtered: boolean
}) {
  const { first, start, end } = monthBounds(month, timezone)
  const days = Array.from({ length: first.daysInMonth }, (_, index) =>
    first.add({ days: index })
  )
  const rows = entries
    .filter((entry) => overlaps(entry, start, end))
    .sort((a, b) => Temporal.ZonedDateTime.compare(a.start, b.start))
  if (!rows.length) return <NoEvents filtered={filtered} />

  const grid: CSSProperties = {
    gridTemplateColumns: `minmax(9rem, 15rem) repeat(${days.length}, minmax(1.75rem, 1fr))`,
    gridTemplateRows: `auto repeat(${rows.length}, 2.75rem)`,
    minWidth: `calc(9rem + ${days.length} * 1.75rem)`,
  }
  return (
    <div className="overflow-x-auto overscroll-x-contain" data-lenis-prevent>
      <div
        role="table"
        aria-label="Event timeline"
        className="grid text-xs"
        style={grid}
      >
        <div role="row" className="contents">
          <div
            role="columnheader"
            className="sticky left-0 z-20 flex items-end border-r border-b bg-card px-3 py-2 font-medium text-muted-foreground"
          >
            Event
          </div>
          {days.map((day) => {
            const isToday = day.equals(today)
            return (
              <div
                key={day.toString()}
                role="columnheader"
                aria-label={day.toLocaleString("en-GB", { dateStyle: "full" })}
                className={cn(
                  "flex flex-col items-center gap-0.5 border-b py-2 text-muted-foreground",
                  day.dayOfWeek > 5 && "bg-muted/50"
                )}
              >
                <span aria-hidden="true">
                  {day.toLocaleString("en-GB", { weekday: "narrow" })}
                </span>
                <span
                  aria-hidden="true"
                  className={cn(
                    "grid size-6 place-items-center rounded-full font-medium text-foreground tabular-nums",
                    isToday && "bg-primary text-primary-foreground"
                  )}
                >
                  {day.day}
                </span>
              </div>
            )
          })}
        </div>
        {days.map((day, index) => (
          <div
            key={`column-${day.toString()}`}
            aria-hidden="true"
            className={cn(
              "border-l border-border/60",
              day.dayOfWeek > 5 && "bg-muted/50",
              day.equals(today) && "bg-primary/5"
            )}
            style={{
              gridColumn: index + 2,
              gridRow: `2 / span ${rows.length}`,
            }}
          />
        ))}
        {rows.map((entry, index) => {
          const row = index + 2
          const startsBefore =
            Temporal.ZonedDateTime.compare(entry.start, start) < 0
          const endsAfter = Temporal.ZonedDateTime.compare(entry.end, end) > 0
          const from = startsBefore ? 0 : entry.start.day - 1
          const to = endsAfter ? days.length - 1 : lastDay(entry).day - 1
          const inactive = isInactive(entry.record.status)
          const range = dateRangeLabel(entry)
          return (
            <div role="row" key={entry.record.id} className="contents">
              <div
                role="rowheader"
                className="sticky left-0 z-10 flex min-w-0 flex-col justify-center border-r border-b bg-card px-3"
                style={{ gridColumn: 1, gridRow: row }}
              >
                <Link
                  href={eventHref(entry.record.id)}
                  className="truncate text-sm font-medium hover:underline"
                  title={entry.record.title}
                >
                  {entry.record.title}
                </Link>
                <span className="truncate text-muted-foreground">{range}</span>
              </div>
              <div
                aria-hidden="true"
                className="border-b border-border/60"
                style={{ gridColumn: "2 / -1", gridRow: row }}
              />
              <div role="cell" className="contents">
                <Link
                  href={eventHref(entry.record.id)}
                  tabIndex={-1}
                  aria-hidden="true"
                  title={`${entry.record.title} · ${range}`}
                  className={cn(
                    "z-[1] mx-0.5 flex h-7 min-w-0 items-center self-center overflow-hidden rounded-md border px-2 font-medium transition-colors",
                    inactive
                      ? "border-border bg-muted text-muted-foreground hover:bg-muted/70"
                      : "border-primary/25 bg-accent text-accent-foreground hover:border-primary/50",
                    startsBefore && "rounded-l-none border-l-0",
                    endsAfter && "rounded-r-none border-r-0"
                  )}
                  style={{
                    gridColumn: `${from + 2} / ${to + 3}`,
                    gridRow: row,
                  }}
                >
                  <span className="truncate">
                    {!startsBefore && (
                      <span className="mr-1.5 tabular-nums opacity-70">
                        {clock(entry.start)}
                      </span>
                    )}
                    {entry.record.title}
                  </span>
                </Link>
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}

/** Day-by-day agenda for the month, easiest to scan on small screens. */
export function EventList({
  entries,
  month,
  today,
  timezone,
  filtered,
}: {
  entries: CalendarEntry[]
  month: Temporal.PlainDate
  today: Temporal.PlainDate
  timezone: string
  filtered: boolean
}) {
  const { first, start, end } = monthBounds(month, timezone)
  const groups = new Map<string, CalendarEntry[]>()
  for (const entry of entries
    .filter((item) => overlaps(item, start, end))
    .sort((a, b) => Temporal.ZonedDateTime.compare(a.start, b.start))) {
    // An event that began last month is listed on the first of this month.
    const day =
      Temporal.PlainDate.compare(entry.start.toPlainDate(), first) < 0
        ? first
        : entry.start.toPlainDate()
    const key = day.toString()
    groups.set(key, [...(groups.get(key) ?? []), entry])
  }
  if (!groups.size) return <NoEvents filtered={filtered} />

  return (
    <ol className="divide-y">
      {[...groups].map(([key, items]) => {
        const day = Temporal.PlainDate.from(key)
        const isToday = day.equals(today)
        return (
          <li
            key={key}
            className="grid gap-3 px-4 py-4 sm:grid-cols-[7rem_minmax(0,1fr)] sm:px-5"
          >
            <h3 className="flex items-baseline gap-2 sm:flex-col sm:gap-0.5">
              <span
                className={cn(
                  "text-2xl leading-none font-semibold tabular-nums",
                  isToday && "text-primary-text"
                )}
              >
                {day.day}
              </span>
              <span className="text-sm text-muted-foreground">
                {isToday
                  ? "Today"
                  : day.toLocaleString("en-GB", { weekday: "long" })}
              </span>
            </h3>
            <ul className="space-y-2">
              {items.map((entry) => {
                const inactive = isInactive(entry.record.status)
                const multiDay = !entry.start
                  .toPlainDate()
                  .equals(lastDay(entry))
                return (
                  <li key={entry.record.id}>
                    <Link
                      href={eventHref(entry.record.id)}
                      className={cn(
                        "grid gap-x-4 gap-y-1 rounded-lg border bg-card px-3 py-2.5 transition-colors hover:bg-muted/50 sm:grid-cols-[6.5rem_minmax(0,1fr)_auto] sm:items-center",
                        inactive && "text-muted-foreground"
                      )}
                    >
                      <span className="text-sm text-muted-foreground tabular-nums">
                        {clock(entry.start)}–{clock(entry.end)}
                        {multiDay && (
                          <span className="block text-xs">
                            until {shortDate(lastDay(entry))}
                          </span>
                        )}
                      </span>
                      <span className="min-w-0">
                        <span className="block font-medium break-words">
                          {entry.record.title}
                        </span>
                        {(entry.record.event_type_name || entry.venue) && (
                          <span className="block truncate text-xs text-muted-foreground">
                            {[entry.record.event_type_name, entry.venue]
                              .filter(Boolean)
                              .join(" · ")}
                          </span>
                        )}
                      </span>
                      <StatusBadge className="w-fit">
                        {statusLabels[entry.record.status]}
                      </StatusBadge>
                    </Link>
                  </li>
                )
              })}
            </ul>
          </li>
        )
      })}
    </ol>
  )
}

/** Month cell chip: no colour stripe, time first, title truncated. */
export function MonthEventChip({
  calendarEvent,
}: {
  calendarEvent: Record<string, unknown>
}) {
  const inactive = Boolean(calendarEvent.inactive)
  return (
    <div
      className={cn(
        "flex w-full min-w-0 items-center gap-1.5 rounded-md px-1.5 py-0.5 text-xs transition-colors",
        inactive
          ? "text-muted-foreground hover:bg-muted"
          : "bg-accent text-accent-foreground hover:bg-accent/70"
      )}
    >
      <span className="shrink-0 tabular-nums opacity-70">
        {String(calendarEvent.label ?? "")}
      </span>
      <span className="min-w-0 truncate font-medium">
        {String(calendarEvent.title ?? "")}
      </span>
    </div>
  )
}

/** Week and day time-grid block, matching the month chips. */
export function TimeGridEventBlock({
  calendarEvent,
}: {
  calendarEvent: Record<string, unknown>
}) {
  const inactive = Boolean(calendarEvent.inactive)
  return (
    <div
      className={cn(
        "flex size-full min-w-0 flex-col overflow-hidden rounded-md border px-2 py-1 text-xs",
        inactive
          ? "border-border bg-muted text-muted-foreground"
          : "border-primary/25 bg-accent text-accent-foreground"
      )}
    >
      <span className="truncate font-medium">
        {String(calendarEvent.title ?? "")}
      </span>
      <span className="truncate tabular-nums opacity-70">
        {String(calendarEvent.timeRange ?? "")}
      </span>
    </div>
  )
}
