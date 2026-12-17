"use client"

import { SearchField } from "@/components/search-field"
import "temporal-polyfill/global"
import "@schedule-x/theme-default/dist/index.css"
import "./event-calendar.css"

import { useEffect, useMemo, useRef, useState } from "react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { cn } from "cn"
import {
  createViewDay,
  createViewMonthAgenda,
  createViewMonthGrid,
  createViewWeek,
  createViewWeekAgenda,
  createViewYearGrid,
} from "@schedule-x/calendar"
import { createCalendarControlsPlugin } from "@schedule-x/calendar-controls"
import { createEventsServicePlugin } from "@schedule-x/events-service"
import { ScheduleXCalendar, useCalendarApp } from "@schedule-x/react"
import {
  CalendarDays,
  CalendarPlus,
  ChevronLeft,
  ChevronRight,
  GanttChart,
  List,
} from "lucide-react"

import { ListToolbar } from "@/components/list-toolbar"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Calendar } from "@/components/ui/calendar"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { StatusBadge } from "@/components/ui/status-badge"
import { Skeleton } from "@/components/ui/skeleton"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import type { EventCalendarRange } from "@/features/events/api/events-api"
import {
  type CalendarEntry,
  EventList,
  EventTimeline,
  MonthEventChip,
  TimeGridEventBlock,
  clock,
  isInactive,
  lastDay,
  statusLabels,
} from "@/features/events/components/event-calendar-views"
import { useEventCalendar } from "@/features/events/hooks/use-events"
import {
  DEFAULT_EVENT_TIME_ZONE,
  formatEventDate,
} from "@/features/events/lib/event-time"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { richTextToPlainText } from "@/lib/description"

const statuses = [
  { value: "ALL", label: "Status" },
  ...Object.entries(statusLabels).map(([value, label]) => ({ value, label })),
]

const timezone = DEFAULT_EVENT_TIME_ZONE
const emptyRange = { range_start: "", range_end: "" }

const calendarViews = [
  { value: "month", label: "Month" },
  { value: "week", label: "Week" },
  { value: "day", label: "Day" },
  { value: "year", label: "Year" },
] as const

type CalendarView = (typeof calendarViews)[number]["value"]

/** How events are shown: the calendar grid, a Gantt-style timeline or a list. */
const displayModes = [
  { value: "calendar", label: "Calendar", icon: CalendarDays },
  { value: "timeline", label: "Timeline", icon: GanttChart },
  { value: "list", label: "List", icon: List },
] as const

type DisplayMode = (typeof displayModes)[number]["value"]

const calendarComponents = {
  headerContent: () => null,
  monthGridEvent: MonthEventChip,
  dateGridEvent: MonthEventChip,
  timeGridEvent: TimeGridEventBlock,
}

// Month cells show one chip per day instead of bars spanning the week, so each
// segment of a multi-day event gets its own id: "<event id>_on_<yyyymmdd>".
// Schedule-X only accepts ids that are valid CSS identifiers.
const SEGMENT = "_on_"

function monthSegments(
  entry: CalendarEntry,
  from: Temporal.PlainDate,
  to: Temporal.PlainDate
) {
  const first = entry.start.toPlainDate()
  const last = lastDay(entry)
  if (first.equals(last)) {
    return [
      {
        id: entry.record.id,
        start: entry.start,
        end: entry.end,
        label: clock(entry.start),
      },
    ]
  }
  const segments = []
  let day = Temporal.PlainDate.compare(first, from) < 0 ? from : first
  while (
    Temporal.PlainDate.compare(day, last) <= 0 &&
    Temporal.PlainDate.compare(day, to) <= 0
  ) {
    const dayStart = day.toZonedDateTime(timezone)
    const dayEnd = day
      .add({ days: 1 })
      .toZonedDateTime(timezone)
      .subtract({ minutes: 1 })
    const start = day.equals(first) ? entry.start : dayStart
    const end =
      Temporal.ZonedDateTime.compare(entry.end, dayEnd) < 0 ? entry.end : dayEnd
    segments.push({
      id: `${entry.record.id}${SEGMENT}${day.toString().replaceAll("-", "")}`,
      start,
      end,
      label: day.equals(first)
        ? clock(entry.start)
        : day.equals(last)
          ? `Until ${clock(entry.end)}`
          : "All day",
    })
    day = day.add({ days: 1 })
  }
  return segments
}

function periodLabel(date: Temporal.PlainDate, view: CalendarView) {
  if (view === "year") return String(date.year)
  if (view === "day") return date.toLocaleString("en-GB", { dateStyle: "long" })
  if (view === "month")
    return date.toLocaleString("en-GB", { month: "long", year: "numeric" })

  const monday = date.subtract({ days: date.dayOfWeek - 1 })
  const sunday = monday.add({ days: 6 })
  const formatter = new Intl.DateTimeFormat("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: timezone,
  })
  return formatter.formatRange(
    monday.toZonedDateTime(timezone).epochMilliseconds,
    sunday.toZonedDateTime(timezone).epochMilliseconds
  )
}

export function EventCalendar() {
  const router = useRouter()
  const access = usePermissions()
  const [selectedDate, setSelectedDate] = useState(() =>
    Temporal.Now.plainDateISO(timezone)
  )
  const [calendarRange, setRange] = useState<EventCalendarRange>()
  const [search, setSearch] = useState("")
  const [status, setStatus] = useState("ALL")
  const [eventsService] = useState(createEventsServicePlugin)
  const [controls] = useState(createCalendarControlsPlugin)
  const [view, setView] = useState<CalendarView>("month")
  const [mode, setMode] = useState<DisplayMode>("calendar")
  const [compact, setCompact] = useState(false)
  const [ready, setReady] = useState(false)
  const gridRef = useRef<HTMLDivElement>(null)
  // The calendar reports its visible range; the timeline and list show one month.
  const monthKey = selectedDate.with({ day: 1 }).toString()
  const range = useMemo<EventCalendarRange | undefined>(() => {
    if (mode === "calendar") return calendarRange
    const first = Temporal.PlainDate.from(monthKey)
    return {
      range_start: first.toZonedDateTime(timezone).toInstant().toString(),
      range_end: first
        .add({ months: 1 })
        .toZonedDateTime(timezone)
        .toInstant()
        .toString(),
    }
  }, [calendarRange, mode, monthKey])
  const query = useEventCalendar(range ?? emptyRange, Boolean(range))
  function updateRange({
    start,
    end,
  }: {
    start: Temporal.ZonedDateTime
    end: Temporal.ZonedDateTime
  }) {
    // Schedule-X ends its range on the last visible day. The API uses an
    // exclusive boundary, so include that day through the next midnight.
    const nextRange = {
      range_start: start.startOfDay().toInstant().toString(),
      range_end: end
        .toPlainDate()
        .add({ days: 1 })
        .toZonedDateTime(timezone)
        .toInstant()
        .toString(),
    }
    setRange((current) =>
      current?.range_start === nextRange.range_start &&
      current.range_end === nextRange.range_end
        ? current
        : nextRange
    )
  }

  const calendar = useCalendarApp({
    timezone,
    locale: "en-GB",
    firstDayOfWeek: 1,
    // The shadcn toolbar selects the matching grid or agenda view.
    isResponsive: false,
    skipAnimations: true,
    selectedDate,
    views: [
      createViewMonthGrid(),
      createViewMonthAgenda(),
      createViewWeek(),
      createViewWeekAgenda(),
      createViewDay(),
      createViewYearGrid(),
    ],
    defaultView: "month-grid",
    monthGridOptions: { nEventsPerDay: 3 },
    calendars: {
      scheduled: {
        colorName: "event",
        lightColors: {
          main: "var(--primary-button)",
          container: "var(--accent)",
          onContainer: "var(--accent-foreground)",
        },
      },
      inactive: {
        colorName: "inactive-event",
        lightColors: {
          main: "var(--muted-foreground)",
          container: "var(--muted)",
          onContainer: "var(--foreground)",
        },
      },
    },
    callbacks: {
      onRangeUpdate: updateRange,
      onRender: (app) => {
        const visibleRange = app.calendarState.range.value
        if (visibleRange) updateRange(visibleRange)
        setReady(true)
      },
      onSelectedDateUpdate: setSelectedDate,
      onClickDate: setSelectedDate,
      onClickAgendaDate: setSelectedDate,
      onDoubleClickYearGridDate: (date) => {
        setSelectedDate(date)
        setView("day")
      },
      onClickDateTime: (dateTime) => setSelectedDate(dateTime.toPlainDate()),
      onClickPlusEvents: setSelectedDate,
      onEventClick: (event) =>
        router.push(
          `/dashboard/events/${encodeURIComponent(String(event.id).split(SEGMENT)[0])}`
        ),
    },
    plugins: [eventsService, controls],
  })

  useEffect(() => {
    const grid = gridRef.current
    if (!grid) return

    const observer = new ResizeObserver(([entry]) =>
      setCompact(entry.contentRect.width < 640)
    )
    observer.observe(grid)
    return () => observer.disconnect()
  }, [])

  useEffect(() => {
    if (!ready) return
    const scheduleView = {
      month: compact ? "month-agenda" : "month-grid",
      week: compact ? "week-agenda" : "week",
      day: "day",
      year: "year-grid",
    }[view]
    if (controls.getView() !== scheduleView) controls.setView(scheduleView)
    if (!controls.getDate().equals(selectedDate)) controls.setDate(selectedDate)
  }, [compact, controls, ready, selectedDate, view])

  function navigate(direction: -1 | 1) {
    const shift =
      mode !== "calendar"
        ? { months: direction }
        : {
            day: { days: direction },
            week: { weeks: direction },
            month: { months: direction },
            year: { years: direction },
          }[view]
    setSelectedDate((date) => date.add(shift))
  }

  const events = useMemo(() => {
    const term = search.trim().toLocaleLowerCase()
    return (query.data ?? []).flatMap((record) => {
      if (!record.start_at || (status !== "ALL" && record.status !== status))
        return []
      const venue = richTextToPlainText(record.venue_name ?? "")
      if (
        term &&
        ![record.title, record.event_type_name, venue]
          .join(" ")
          .toLocaleLowerCase()
          .includes(term)
      )
        return []
      const start = Temporal.Instant.from(record.start_at).toZonedDateTimeISO(
        timezone
      )
      const end = record.end_at
        ? Temporal.Instant.from(record.end_at).toZonedDateTimeISO(timezone)
        : start.add({ minutes: 1 })
      return [{ record, venue, start, end }]
    })
  }, [query.data, search, status])

  const monthGrid = view === "month" && !compact
  useEffect(() => {
    if (!calendar) return
    const from = range
      ? Temporal.Instant.from(range.range_start)
          .toZonedDateTimeISO(timezone)
          .toPlainDate()
      : selectedDate
    const to = range
      ? Temporal.Instant.from(range.range_end)
          .toZonedDateTimeISO(timezone)
          .toPlainDate()
      : selectedDate
    eventsService.set(
      events.flatMap((entry) => {
        const shared = {
          title: entry.record.title,
          inactive: isInactive(entry.record.status),
          timeRange: `${clock(entry.start)}–${clock(entry.end)}`,
          calendarId: isInactive(entry.record.status)
            ? "inactive"
            : "scheduled",
        }
        if (monthGrid)
          return monthSegments(entry, from, to).map((segment) => ({
            ...shared,
            ...segment,
          }))
        return [
          {
            ...shared,
            id: entry.record.id,
            start: entry.start,
            end: entry.end,
            label: clock(entry.start),
          },
        ]
      })
    )
    // The selected date only matters before the first range arrives.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [calendar, events, eventsService, monthGrid, range])

  const dayStart = selectedDate.toZonedDateTime(timezone)
  const dayEnd = selectedDate.add({ days: 1 }).toZonedDateTime(timezone)
  const agenda = events.filter(
    ({ start, end }) =>
      Temporal.ZonedDateTime.compare(start, dayEnd) < 0 &&
      Temporal.ZonedDateTime.compare(end, dayStart) > 0
  )
  const today = Temporal.Now.plainDateISO(timezone)
  const filtered = Boolean(search.trim()) || status !== "ALL"
  const canCreate = access.can("events.create")
  const canCreateOnDate =
    canCreate &&
    Temporal.PlainDate.compare(
      selectedDate,
      Temporal.Now.plainDateISO(timezone)
    ) > 0

  return (
    <section aria-label="Event calendar" className="@container space-y-4">
      <ListToolbar
        onRefresh={range ? () => void query.refetch() : undefined}
        refreshing={query.isFetching}
        actions={
          canCreate && (
            <Button
              nativeButton={false}
              render={<Link href="/dashboard/events/new" />}
            >
              <CalendarPlus /> Add event
            </Button>
          )
        }
        primaryControl={
          <SearchField
            label="Search calendar events"
            value={search}
            onChange={(next) => setSearch(next)}
          />
        }
      >
        <Select
          items={statuses}
          value={status}
          onValueChange={(value) => setStatus(value ?? "ALL")}
        >
          <SelectTrigger aria-label="Event status" className="w-40 bg-card">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {statuses.map((item) => (
              <SelectItem key={item.value} value={item.value}>
                {item.label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </ListToolbar>

      <div
        className={cn(
          "grid min-w-0 items-start gap-4",
          mode === "calendar" && "@min-[64rem]:grid-cols-[minmax(0,1fr)_18rem]"
        )}
      >
        <div className="min-w-0 space-y-3">
          {query.isError && (
            <Alert variant="destructive">
              <AlertTitle>Could not load calendar events</AlertTitle>
              <AlertDescription>{query.error.message}</AlertDescription>
              <Button
                variant="outline"
                size="sm"
                className="mt-2 w-fit"
                onClick={() => void query.refetch()}
              >
                Retry
              </Button>
            </Alert>
          )}
          <Card className="gap-0 overflow-hidden py-0">
            <Tabs
              value={mode}
              onValueChange={(value) => setMode(value as DisplayMode)}
              className="gap-0"
            >
              <CardHeader className="flex flex-wrap items-center justify-between gap-3 border-b bg-card py-3">
                <div className="flex min-w-0 flex-wrap items-center gap-2">
                  <div className="flex items-center gap-1">
                    <Button
                      variant="outline"
                      onClick={() =>
                        setSelectedDate(Temporal.Now.plainDateISO(timezone))
                      }
                    >
                      Today
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon"
                      aria-label="Previous period"
                      onClick={() => navigate(-1)}
                    >
                      <ChevronLeft />
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon"
                      aria-label="Next period"
                      onClick={() => navigate(1)}
                    >
                      <ChevronRight />
                    </Button>
                  </div>
                  <CardTitle aria-live="polite">
                    {periodLabel(
                      selectedDate,
                      mode === "calendar" ? view : "month"
                    )}
                  </CardTitle>
                </div>
                <div className="flex min-w-0 flex-wrap items-center gap-2">
                  <TabsList aria-label="Show events as">
                    {displayModes.map(({ value, label, icon: Icon }) => (
                      <TabsTrigger key={value} value={value}>
                        <Icon aria-hidden="true" /> {label}
                      </TabsTrigger>
                    ))}
                  </TabsList>
                  {mode === "calendar" && (
                    <Select
                      items={calendarViews}
                      value={view}
                      onValueChange={(value) => value && setView(value)}
                    >
                      <SelectTrigger
                        aria-label="Calendar view"
                        className="w-24 bg-card"
                      >
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        {calendarViews.map(({ value, label }) => (
                          <SelectItem key={value} value={value}>
                            {label}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  )}
                  <div className="w-40 max-w-full">
                    <label htmlFor="event-calendar-date" className="sr-only">
                      Calendar date
                    </label>
                    <Calendar
                      id="event-calendar-date"
                      triggerLabel="Choose calendar date"
                      value={selectedDate.toString()}
                      onValueChange={(value) => {
                        if (value)
                          setSelectedDate(Temporal.PlainDate.from(value))
                      }}
                      futureYears={10}
                    />
                  </div>
                </div>
              </CardHeader>
              {/* Kept mounted so the calendar keeps its state between views. */}
              <TabsContent value="calendar" keepMounted>
                <div
                  ref={gridRef}
                  className="vmis-event-calendar min-w-0"
                  aria-busy={query.isFetching}
                >
                  <ScheduleXCalendar
                    calendarApp={calendar}
                    customComponents={calendarComponents}
                  />
                </div>
              </TabsContent>
              <TabsContent value="timeline" aria-busy={query.isFetching}>
                {query.isPending ? (
                  <PanelLoading />
                ) : (
                  <EventTimeline
                    entries={events}
                    month={selectedDate}
                    today={today}
                    timezone={timezone}
                    filtered={filtered}
                  />
                )}
              </TabsContent>
              <TabsContent value="list" aria-busy={query.isFetching}>
                {query.isPending ? (
                  <PanelLoading />
                ) : (
                  <EventList
                    entries={events}
                    month={selectedDate}
                    today={today}
                    timezone={timezone}
                    filtered={filtered}
                  />
                )}
              </TabsContent>
            </Tabs>
          </Card>
        </div>
        {mode === "calendar" && (
          <Card>
            <CardHeader>
              <CardTitle>
                {selectedDate.toLocaleString("en-GB", { dateStyle: "full" })}
              </CardTitle>
              <p className="text-xs text-muted-foreground">{timezone}</p>
            </CardHeader>
            <CardContent className="space-y-3" aria-busy={query.isFetching}>
              {query.isPending ? (
                <div
                  className="space-y-1.5"
                  aria-label="Loading events"
                  role="status"
                >
                  <Skeleton className="h-5 w-3/4" />
                  <Skeleton className="h-4 w-2/3" />
                  <Skeleton className="h-5 w-20" />
                </div>
              ) : agenda.length ? (
                <ul className="divide-y divide-border">
                  {agenda.map(({ record, venue }) => (
                    <li
                      key={record.id}
                      className="space-y-1.5 py-3 first:pt-0 last:pb-0"
                    >
                      <Link
                        href={`/dashboard/events/${record.id}`}
                        className="block font-medium break-words hover:underline"
                      >
                        {record.title}
                      </Link>
                      <p className="text-xs text-muted-foreground">
                        {formatEventDate(record.start_at, timezone)}
                      </p>
                      {venue && (
                        <p className="text-xs break-words text-muted-foreground">
                          {venue}
                        </p>
                      )}
                      <StatusBadge>{statusLabels[record.status]}</StatusBadge>
                    </li>
                  ))}
                </ul>
              ) : (
                !query.isError && (
                  <p className="text-sm text-muted-foreground">
                    No events scheduled for this date.
                  </p>
                )
              )}
              {canCreateOnDate && (
                <Button
                  variant="outline"
                  nativeButton={false}
                  render={
                    <Link
                      href={`/dashboard/events/new?start_date=${selectedDate.toString()}`}
                    />
                  }
                >
                  <CalendarPlus /> Add event on this date
                </Button>
              )}
            </CardContent>
          </Card>
        )}
      </div>
    </section>
  )
}

function PanelLoading() {
  return (
    <div className="space-y-2 p-5" role="status" aria-label="Loading events">
      <Skeleton className="h-9 w-full" />
      <Skeleton className="h-9 w-5/6" />
      <Skeleton className="h-9 w-2/3" />
    </div>
  )
}
