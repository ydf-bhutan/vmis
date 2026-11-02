"use client"

import { useState } from "react"
import { useRouter } from "next/navigation"
import { CalendarDays } from "lucide-react"
import { PageTitle } from "@/components/page-title"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { useEventCalendar } from "@/features/events/hooks/use-events"
import type { EventStatus } from "@/features/events/api/events-api"
import {
  DEFAULT_EVENT_TIME_ZONE,
  eventDateKey,
  formatEventDate,
} from "@/features/events/lib/event-time"
import { richTextToPlainText } from "@/lib/description"
import { EventCalendarTab } from "@/features/events/components/event-details/event-calendar-tab"
import type { CalendarView } from "@/features/events/components/event-details/event-details-tabs-context"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"

function dateKey(date: Date) {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, "0")
  const day = String(date.getDate()).padStart(2, "0")
  return `${year}-${month}-${day}`
}

function monthGridRange(month: Date) {
  const start = new Date(month.getFullYear(), month.getMonth(), 1)
  start.setDate(start.getDate() - start.getDay())
  const end = new Date(month.getFullYear(), month.getMonth() + 1, 1)
  end.setDate(end.getDate() + (6 - end.getDay()) + 1)
  return { start, end }
}

function calendarRangeForView(date: Date, view: CalendarView) {
  if (view === "year") {
    return {
      start: new Date(date.getFullYear(), 0, 1),
      end: new Date(date.getFullYear() + 1, 0, 1),
    }
  }
  if (view === "day") {
    const start = new Date(date.getFullYear(), date.getMonth(), date.getDate())
    const end = new Date(start)
    end.setDate(end.getDate() + 1)
    return { start, end }
  }
  if (view === "week") {
    const start = new Date(date.getFullYear(), date.getMonth(), date.getDate())
    start.setDate(start.getDate() - start.getDay())
    const end = new Date(start)
    end.setDate(end.getDate() + 7)
    return { start, end }
  }
  return monthGridRange(date)
}

function weekDays(date: Date) {
  const { start } = calendarRangeForView(date, "week")
  return Array.from({ length: 7 }, (_, index) => {
    const day = new Date(start)
    day.setDate(day.getDate() + index)
    return day
  })
}

function monthGridDays(month: Date) {
  const { start, end } = monthGridRange(month)
  const days: Date[] = []
  for (
    const cursor = new Date(start);
    cursor < end;
    cursor.setDate(cursor.getDate() + 1)
  ) {
    days.push(new Date(cursor))
  }
  return days
}

function eventStatusLabel(status: EventStatus) {
  return status === "PENDING_APPROVAL"
    ? "Awaiting approval"
    : status.charAt(0) + status.slice(1).toLowerCase().replaceAll("_", " ")
}

function eventStatusClass(status: EventStatus) {
  if (status === "OPEN") return "border-border bg-background text-foreground"
  if (status === "FULL" || status === "PENDING_APPROVAL")
    return "border-amber-200 bg-amber-100 text-amber-700 dark:border-amber-900 dark:bg-amber-950 dark:text-amber-300"
  if (status === "COMPLETED" || status === "ARCHIVED")
    return "border-transparent bg-muted text-muted-foreground"
  if (status === "REJECTED" || status === "CANCELLED")
    return "border-red-200 bg-red-100 text-red-700 dark:border-red-900 dark:bg-red-950 dark:text-red-300"
  return "border-border bg-muted/50 text-muted-foreground"
}

export function EventCalendarPage() {
  return (
    <PermissionGate permissions="events.read">
      <EventCalendarContent />
    </PermissionGate>
  )
}

function EventCalendarContent() {
  const router = useRouter()
  const access = usePermissions()
  const [calendarMonth, setCalendarMonth] = useState(
    () => new Date(new Date().getFullYear(), new Date().getMonth(), 1)
  )
  const [calendarDate, setCalendarDate] = useState(() => dateKey(new Date()))
  const [calendarView, setCalendarView] = useState<CalendarView>("month")
  const [calendarSearch, setCalendarSearch] = useState("")
  const [calendarStatus, setCalendarStatus] = useState("ALL")
  const selectedDate = new Date(`${calendarDate}T00:00:00`)
  const calendarRange = calendarRangeForView(selectedDate, calendarView)
  const calendarQuery = useEventCalendar({
    range_start: calendarRange.start.toISOString(),
    range_end: calendarRange.end.toISOString(),
  })
  const filteredCalendarEvents = (calendarQuery.data ?? []).filter((item) => {
    const search = calendarSearch.trim().toLocaleLowerCase()
    const matchesSearch =
      !search ||
      [
        item.title,
        richTextToPlainText(item.venue_name ?? ""),
        item.event_type_name,
      ]
        .join(" ")
        .toLocaleLowerCase()
        .includes(search)
    return (
      matchesSearch &&
      (calendarStatus === "ALL" || item.status === calendarStatus)
    )
  })
  function eventsOnCalendarDate(date: Date) {
    const key = dateKey(date)
    return filteredCalendarEvents.filter((item) => {
      if (!item.start_at) return false
      const start = eventDateKey(item.start_at, item.timezone_name)
      const end = eventDateKey(item.end_at ?? item.start_at, item.timezone_name)
      return start <= key && end >= key
    })
  }
  const selectedCalendarEvents = filteredCalendarEvents.filter((item) => {
    if (!item.start_at) return false
    return (
      eventDateKey(item.start_at, item.timezone_name) <= calendarDate &&
      eventDateKey(item.end_at ?? item.start_at, item.timezone_name) >=
        calendarDate
    )
  })
  function navigateCalendar(amount: number) {
    const next = new Date(selectedDate)
    if (calendarView === "year") next.setFullYear(next.getFullYear() + amount)
    else if (calendarView === "month") next.setMonth(next.getMonth() + amount)
    else if (calendarView === "week") next.setDate(next.getDate() + amount * 7)
    else next.setDate(next.getDate() + amount)
    setCalendarDate(dateKey(next))
    setCalendarMonth(new Date(next.getFullYear(), next.getMonth(), 1))
  }
  function selectCalendarDate(date: Date) {
    setCalendarDate(dateKey(date))
    setCalendarMonth(new Date(date.getFullYear(), date.getMonth(), 1))
  }
  function createEvent() {
    router.push("/dashboard/events/new")
  }
  function createEventOnDate(date: Date) {
    if (!access.can("events.create")) {
      selectCalendarDate(date)
      return
    }
    router.push(`/dashboard/events/new?start_date=${dateKey(date)}`)
  }

  const context = {
    formatDate: (value: string | null, timeZone?: string) =>
      formatEventDate(value, timeZone ?? DEFAULT_EVENT_TIME_ZONE),
    eventStatusLabel,
    eventStatusClass,
    calendarView,
    setCalendarView,
    calendarDate,
    setCalendarDate,
    calendarMonth,
    setCalendarMonth,
    calendarSearch,
    setCalendarSearch,
    calendarStatus,
    setCalendarStatus,
    calendarQuery,
    dateKey,
    monthGridDays,
    calendarDays: monthGridDays(calendarMonth),
    selectedDate,
    calendarWeekDays: weekDays(selectedDate),
    selectedCalendarEvents,
    eventsOnCalendarDate,
    navigateCalendar,
    selectCalendarDate,
    canCreateEvent: access.can("events.create"),
    createEvent,
    createEventOnDate,
  }

  return (
    <main className="mx-auto w-full max-w-none space-y-5 p-5 sm:p-7 lg:p-8">
      <PageTitle icon={CalendarDays}>Event Calendar</PageTitle>
      <EventCalendarTab context={context} />
    </main>
  )
}
