"use client"

import Link from "next/link"
import type { EventDetailsTabsContext } from "./event-details-tabs-context"
import type { CalendarView } from "./event-details-tabs-context"
import { EmptyState } from "@/components/empty-state"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { Input } from "@/components/ui/input"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { TabsContent } from "@/components/ui/tabs"
import { ChevronLeft, ChevronRight } from "lucide-react"
import { richTextToPlainText } from "@/lib/description"
export function EventCalendarTab({
  context,
}: {
  context: EventDetailsTabsContext
}) {
  const {
    formatDate,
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
    calendarDays,
    selectedDate,
    calendarWeekDays,
    selectedCalendarEvents,
    eventsOnCalendarDate,
    navigateCalendar,
    selectCalendarDate,
    dateKey,
    monthGridDays,
  } = context
  return (
    <TabsContent value="calendar" className="space-y-4">
      <section aria-label="Event calendar" className="space-y-4">
        <div>
          <div>
            <h2 className="text-lg font-semibold">Event Calendar</h2>
            <p className="text-sm text-muted-foreground">
              Browse visible events by month and select a date to see its
              schedule.
            </p>
          </div>
        </div>
        <Card>
          <CardHeader className="p-4">
            <div className="flex w-full min-w-0 flex-nowrap items-center gap-1.5 sm:gap-2">
              <Button
                variant="outline"
                size="sm"
                className="shrink-0 px-2 sm:px-3"
                onClick={() => {
                  const today = new Date()
                  setCalendarMonth(
                    new Date(today.getFullYear(), today.getMonth(), 1)
                  )
                  setCalendarDate(dateKey(today))
                }}
              >
                Today
              </Button>
              <Button
                variant="ghost"
                size="icon"
                className="shrink-0"
                aria-label={`Previous ${calendarView}`}
                onClick={() => navigateCalendar(-1)}
              >
                <ChevronLeft className="size-4" />
              </Button>
              <Button
                variant="ghost"
                size="icon"
                className="shrink-0"
                aria-label={`Next ${calendarView}`}
                onClick={() => navigateCalendar(1)}
              >
                <ChevronRight className="size-4" />
              </Button>
              <CardTitle className="min-w-0 flex-1 truncate text-sm sm:text-base">
                {calendarView === "year"
                  ? selectedDate.getFullYear()
                  : calendarView === "day"
                    ? selectedDate.toLocaleDateString(undefined, {
                        dateStyle: "full",
                      })
                    : calendarView === "week"
                      ? `${calendarWeekDays[0].toLocaleDateString(undefined, { month: "short", day: "numeric" })} – ${calendarWeekDays[6].toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" })}`
                      : calendarMonth.toLocaleDateString(undefined, {
                          month: "long",
                          year: "numeric",
                        })}
              </CardTitle>
              <Select
                value={calendarView}
                onValueChange={(value) =>
                  setCalendarView((value ?? "month") as CalendarView)
                }
              >
                <SelectTrigger
                  className="w-24 shrink-0 sm:w-36"
                  aria-label="Calendar view"
                >
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="day">Day</SelectItem>
                  <SelectItem value="week">Week</SelectItem>
                  <SelectItem value="month">Month</SelectItem>
                  <SelectItem value="year">Year</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </CardHeader>
          <CardContent>
            {calendarQuery.isPending ? (
              <div className="grid grid-cols-7 gap-2">
                {Array.from({ length: 35 }, (_, index) => (
                  <Skeleton key={index} className="h-20 w-full" />
                ))}
              </div>
            ) : calendarQuery.isError ? (
              <div role="alert" className="space-y-3">
                <p className="text-sm text-destructive">
                  Could not load calendar events. {calendarQuery.error.message}
                </p>
                <Button
                  variant="outline"
                  onClick={() => void calendarQuery.refetch()}
                >
                  Retry
                </Button>
              </div>
            ) : (
              <div className="grid gap-4 xl:grid-cols-[280px_minmax(0,1fr)]">
                <aside className="space-y-4">
                  <Card>
                    <CardHeader className="pb-2">
                      <CardTitle className="text-base">
                        {calendarMonth.toLocaleDateString(undefined, {
                          month: "long",
                          year: "numeric",
                        })}
                      </CardTitle>
                    </CardHeader>
                    <CardContent>
                      <div className="mb-2 grid grid-cols-7 text-center text-xs text-muted-foreground">
                        {["Su", "Mo", "Tu", "We", "Th", "Fr", "Sa"].map(
                          (day) => (
                            <span key={day} className="py-1">
                              {day}
                            </span>
                          )
                        )}
                      </div>
                      <div className="grid grid-cols-7 gap-1">
                        {calendarDays.map((day) => {
                          const key = dateKey(day)
                          return (
                            <Button
                              key={key}
                              variant={
                                calendarDate === key ? "default" : "ghost"
                              }
                              size="icon"
                              aria-label={day.toLocaleDateString(undefined, {
                                dateStyle: "full",
                              })}
                              aria-pressed={calendarDate === key}
                              onClick={() => selectCalendarDate(day)}
                              className={`p-0 ${day.getMonth() !== calendarMonth.getMonth() ? "text-muted-foreground/50" : ""}`}
                            >
                              {day.getDate()}
                            </Button>
                          )
                        })}
                      </div>
                    </CardContent>
                  </Card>
                  <Card>
                    <CardHeader className="pb-3">
                      <CardTitle className="text-base">
                        Filter Event Details
                      </CardTitle>
                    </CardHeader>
                    <CardContent className="space-y-3">
                      <Input
                        value={calendarSearch}
                        onChange={(event) =>
                          setCalendarSearch(event.target.value)
                        }
                        placeholder="Search events"
                        aria-label="Search calendar events"
                      />
                      <Select
                        value={calendarStatus}
                        onValueChange={(value) =>
                          setCalendarStatus(value ?? "ALL")
                        }
                      >
                        <SelectTrigger aria-label="Filter calendar by status">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="ALL">All statuses</SelectItem>
                          <SelectItem value="OPEN">Open</SelectItem>
                          <SelectItem value="FULL">Full</SelectItem>
                          <SelectItem value="PENDING_APPROVAL">
                            Awaiting approval
                          </SelectItem>
                          <SelectItem value="COMPLETED">Completed</SelectItem>
                          <SelectItem value="CANCELLED">Cancelled</SelectItem>
                          <SelectItem value="REJECTED">Rejected</SelectItem>
                        </SelectContent>
                      </Select>
                    </CardContent>
                  </Card>
                </aside>
                <div className="min-w-0">
                  {calendarView === "year" ? (
                    <div className="grid gap-3 sm:grid-cols-2 2xl:grid-cols-3">
                      {Array.from({ length: 12 }, (_, monthIndex) => {
                        const month = new Date(
                          selectedDate.getFullYear(),
                          monthIndex,
                          1
                        )
                        const days = monthGridDays(month)
                        return (
                          <Card key={monthIndex}>
                            <CardHeader className="p-3 pb-1">
                              <Button
                                variant="link"
                                className="h-auto justify-start p-0 font-semibold"
                                onClick={() => {
                                  selectCalendarDate(month)
                                  setCalendarView("month")
                                }}
                              >
                                {month.toLocaleDateString(undefined, {
                                  month: "long",
                                })}
                              </Button>
                            </CardHeader>
                            <CardContent className="p-3 pt-1">
                              <div className="mb-1 grid grid-cols-7 text-center text-[10px] text-muted-foreground">
                                {["S", "M", "T", "W", "T", "F", "S"].map(
                                  (weekday, index) => (
                                    <span key={`${weekday}-${index}`}>
                                      {weekday}
                                    </span>
                                  )
                                )}
                              </div>
                              <div className="grid grid-cols-7 gap-px overflow-hidden rounded border border-border bg-border">
                                {days.map((day) => {
                                  const key = dateKey(day)
                                  const hasEvents =
                                    eventsOnCalendarDate(day).length > 0
                                  return (
                                    <Button
                                      key={key}
                                      variant="ghost"
                                      size="icon"
                                      aria-label={day.toLocaleDateString(
                                        undefined,
                                        { dateStyle: "full" }
                                      )}
                                      onClick={() => {
                                        selectCalendarDate(day)
                                        setCalendarView("day")
                                      }}
                                      className={`relative h-7 w-full rounded-none border-0 bg-background p-0 text-xs hover:bg-muted ${day.getMonth() !== monthIndex ? "text-muted-foreground/50" : ""} ${calendarDate === key ? "bg-muted ring-1 ring-primary ring-inset" : ""}`}
                                    >
                                      {day.getDate()}
                                      {hasEvents && (
                                        <span className="absolute bottom-0.5 size-1 rounded-full bg-primary" />
                                      )}
                                    </Button>
                                  )
                                })}
                              </div>
                            </CardContent>
                          </Card>
                        )
                      })}
                    </div>
                  ) : calendarView === "day" ? (
                    <div className="space-y-3">
                      {eventsOnCalendarDate(selectedDate).map((item) => (
                        <Link
                          key={item.id}
                          href={`/dashboard/events/${item.id}`}
                          className="block rounded-lg border bg-card p-4 transition-colors hover:bg-muted/50"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="font-medium">{item.title}</span>
                            <Badge
                              variant="outline"
                              className={eventStatusClass(item.status)}
                            >
                              {eventStatusLabel(item.status)}
                            </Badge>
                          </div>
                          <p className="mt-2 text-sm text-muted-foreground">
                            {formatDate(item.start_at)} –{" "}
                            {formatDate(item.end_at)}
                            {item.venue_name
                              ? ` · ${richTextToPlainText(item.venue_name)}`
                              : ""}
                          </p>
                        </Link>
                      ))}
                      {eventsOnCalendarDate(selectedDate).length === 0 && (
                        <EmptyState
                          title="No events on this date"
                          description="Choose another date to view scheduled events."
                          className="py-8 sm:py-8"
                        />
                      )}
                    </div>
                  ) : calendarView === "week" ? (
                    <div>
                      <div className="mb-2 grid grid-cols-7 border-b border-border text-center text-xs text-muted-foreground">
                        {calendarWeekDays.map((day) => (
                          <span key={dateKey(day)} className="py-2">
                            {day.toLocaleDateString(undefined, {
                              weekday: "short",
                              day: "numeric",
                            })}
                          </span>
                        ))}
                      </div>
                      <div className="grid grid-cols-7 gap-px overflow-hidden rounded-lg border border-border/70 bg-border/70">
                        {calendarWeekDays.map((day) => {
                          const key = dateKey(day)
                          const dayEvents = eventsOnCalendarDate(day)
                          return (
                            <div
                              key={key}
                              className={`min-h-72 min-w-0 space-y-2 bg-background p-2 ${calendarDate === key ? "ring-2 ring-primary ring-inset" : ""}`}
                            >
                              {dayEvents.map((item) => (
                                <Link
                                  key={item.id}
                                  href={`/dashboard/events/${item.id}`}
                                  className="block truncate rounded bg-orange-100 px-2 py-1 text-xs text-orange-950 hover:bg-orange-200 dark:bg-orange-950 dark:text-orange-100"
                                  title={item.title}
                                >
                                  {item.title}
                                </Link>
                              ))}
                              <Button
                                variant="ghost"
                                size="sm"
                                onClick={() => selectCalendarDate(day)}
                                className="w-full justify-start p-1 text-xs"
                              >
                                View day
                              </Button>
                            </div>
                          )
                        })}
                      </div>
                    </div>
                  ) : (
                    <>
                      <div className="mb-2 grid grid-cols-7 border-b border-border text-center text-xs text-muted-foreground">
                        {[
                          "Sunday",
                          "Monday",
                          "Tuesday",
                          "Wednesday",
                          "Thursday",
                          "Friday",
                          "Saturday",
                        ].map((day) => (
                          <span key={day} className="py-2">
                            {day.slice(0, 3)}
                          </span>
                        ))}
                      </div>
                      <div className="grid grid-cols-7 gap-px overflow-hidden rounded-lg border border-border bg-border">
                        {calendarDays.map((day) => {
                          const key = dateKey(day)
                          const dayEvents = eventsOnCalendarDate(day)
                          const inMonth =
                            day.getMonth() === calendarMonth.getMonth()
                          return (
                            <Button
                              key={key}
                              type="button"
                              variant="ghost"
                              size="sm"
                              aria-pressed={calendarDate === key}
                              onClick={() => selectCalendarDate(day)}
                              className={`h-auto min-h-24 w-full min-w-0 flex-col items-start justify-start rounded-none border-0 bg-background p-2 text-left whitespace-normal hover:bg-muted/50 ${!inMonth ? "text-muted-foreground/60" : ""} ${calendarDate === key ? "bg-muted/50 ring-1 ring-primary ring-inset" : ""}`}
                            >
                              <span
                                className={`inline-flex size-7 items-center justify-center rounded-full text-sm ${dateKey(new Date()) === key ? "bg-primary text-primary-foreground" : ""}`}
                              >
                                {day.getDate()}
                              </span>
                              <span className="mt-1 block space-y-1">
                                {dayEvents.slice(0, 2).map((item) => (
                                  <span
                                    key={item.id}
                                    className="block truncate rounded bg-orange-100 px-1.5 py-0.5 text-[11px] text-orange-950 dark:bg-orange-950 dark:text-orange-100"
                                  >
                                    {item.title}
                                  </span>
                                ))}
                                {dayEvents.length > 2 && (
                                  <span className="block text-[11px] text-muted-foreground">
                                    +{dayEvents.length - 2} more
                                  </span>
                                )}
                              </span>
                            </Button>
                          )
                        })}
                      </div>
                    </>
                  )}
                </div>
              </div>
            )}
          </CardContent>
        </Card>
        {calendarView !== "day" && (
          <section aria-live="polite" className="space-y-3">
            <h3 className="font-semibold">
              {new Date(`${calendarDate}T00:00:00`).toLocaleDateString(
                undefined,
                { dateStyle: "full" }
              )}
            </h3>
            {calendarQuery.isSuccess && selectedCalendarEvents.length ? (
              selectedCalendarEvents.map((item) => (
                <Link
                  key={item.id}
                  href={`/dashboard/events/${item.id}`}
                  className="block rounded-lg border bg-card p-4 transition-colors hover:bg-muted/50"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-medium">{item.title}</span>
                    <Badge
                      variant="outline"
                      className={eventStatusClass(item.status)}
                    >
                      {eventStatusLabel(item.status)}
                    </Badge>
                  </div>
                  <p className="mt-2 text-sm text-muted-foreground">
                    {formatDate(item.start_at)} – {formatDate(item.end_at)}
                    {item.venue_name
                      ? ` · ${richTextToPlainText(item.venue_name)}`
                      : ""}
                  </p>
                </Link>
              ))
            ) : calendarQuery.isSuccess ? (
              <EmptyState
                title="No events on this date"
                description="Choose another date to view scheduled events."
                className="py-8 sm:py-8"
              />
            ) : null}
          </section>
        )}
      </section>
    </TabsContent>
  )
}
