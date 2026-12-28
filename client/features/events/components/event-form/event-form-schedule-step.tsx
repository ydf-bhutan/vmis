"use client"

import { Calendar } from "@/components/ui/calendar"
import { EVENT_TIME_ZONES } from "@/features/events/lib/event-time"
import { FieldError } from "@/components/ui/field"
import { Label } from "@/components/ui/label"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { DescriptionEditor } from "@/components/description-editor"
import { Input } from "@/components/ui/input"
import { Checkbox } from "@/components/ui/checkbox"
import { countWords, richTextToPlainText } from "@/lib/description"
import { EVENT_VENUE_WORD_LIMIT } from "@/features/events/lib/event-rich-text-limits"
import { localDateTimeToIso } from "@/features/events/lib/event-time"
import { getMeetingLinkDetails } from "@/features/events/lib/meeting-link"
import { Button } from "@/components/ui/button"
import { Plus, Trash2 } from "lucide-react"
import type { FormValues } from "./event-form-types"
import type { ScheduleSessionForm } from "./event-form-types"
import type { EventFormStepContext } from "./event-form-step-context"

function scheduledHours(startAt: string, endAt: string, timeZone: string) {
  if (!startAt || !endAt) return ""
  try {
    const start = new Date(localDateTimeToIso(startAt, timeZone)).getTime()
    const end = new Date(localDateTimeToIso(endAt, timeZone)).getTime()
    const hours = (end - start) / 3_600_000
    return hours > 0 ? String(Math.round(hours * 100) / 100) : ""
  } catch {
    return ""
  }
}

function hoursMatchDuration(
  serviceHours: string,
  startAt: string,
  endAt: string,
  timeZone: string
) {
  if (!serviceHours) return true
  const enteredHours = Number(serviceHours)
  const durationHours = Number(scheduledHours(startAt, endAt, timeZone))
  return (
    Number.isFinite(enteredHours) &&
    Number.isFinite(durationHours) &&
    Math.abs(enteredHours - durationHours) < 0.01
  )
}

function totalSessionHours(sessions: ScheduleSessionForm[]) {
  return sessions.reduce((total, session) => {
    const value = Number(session.serviceHours)
    return total + (Number.isFinite(value) ? value : 0)
  }, 0)
}

function localDateString(date: Date) {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`
}

export function EventFormScheduleStep({
  context,
}: {
  context: EventFormStepContext
}) {
  const {
    values,
    fieldErrors,
    update,
    localDatePart,
    localTimePart,
    firstAllowedEventDate,
  } = context
  const meetingPreview = getMeetingLinkDetails(values.meetingLink)
  const spansDates = Boolean(
    values.startAt &&
    values.endAt &&
    localDatePart(values.startAt) !== localDatePart(values.endAt)
  )
  const usesDailySessions = spansDates && !values.singleOvernightSession

  function buildDailySessions(startAt: string, endAt: string) {
    const firstDate = localDatePart(startAt)
    const lastDate = localDatePart(endAt)
    if (!firstDate || !lastDate || firstDate >= lastDate) return []
    const existingByDate = new Map(
      values.sessions.map((session) => [session.date, session])
    )
    const previousStartTime = localTimePart(values.startAt, "09:00")
    const previousEndTime = localTimePart(values.endAt, "17:00")
    const nextStartTime = localTimePart(startAt, "09:00")
    const nextEndTime = localTimePart(endAt, "17:00")
    const sessions: ScheduleSessionForm[] = []
    const current = new Date(`${firstDate}T00:00:00Z`)
    const last = new Date(`${lastDate}T00:00:00Z`)
    while (current <= last) {
      const date = current.toISOString().slice(0, 10)
      const existing = existingByDate.get(date)
      const sessionStart =
        date === firstDate
          ? startAt
          : existing &&
              localTimePart(existing.startAt, previousStartTime) !==
                previousStartTime
            ? existing.startAt
            : `${date}T${nextStartTime}`
      const sessionEnd =
        date === lastDate
          ? endAt
          : existing &&
              localTimePart(existing.endAt, previousEndTime) !== previousEndTime
            ? existing.endAt
            : `${date}T${nextEndTime}`
      const serviceHours =
        existing &&
        !hoursMatchDuration(
          existing.serviceHours,
          existing.startAt,
          existing.endAt,
          values.timezoneName
        )
          ? existing.serviceHours
          : scheduledHours(sessionStart, sessionEnd, values.timezoneName)
      sessions.push({
        date,
        startAt: sessionStart,
        endAt: sessionEnd,
        serviceHours,
      })
      current.setUTCDate(current.getUTCDate() + 1)
    }
    return sessions
  }

  function updateSchedule(field: "startAt" | "endAt", value: string) {
    const startAt = field === "startAt" ? value : values.startAt
    const endAt = field === "endAt" ? value : values.endAt
    update(field, value)
    const sessions =
      !values.singleOvernightSession &&
      startAt &&
      endAt &&
      localDatePart(startAt) !== localDatePart(endAt)
        ? buildDailySessions(startAt, endAt)
        : []
    update("sessions", sessions)
    update(
      "serviceHours",
      sessions.length
        ? String(totalSessionHours(sessions))
        : scheduledHours(startAt, endAt, values.timezoneName)
    )
  }

  function toggleOvernightSession(checked: boolean) {
    update("singleOvernightSession", checked)
    const sessions = checked
      ? []
      : buildDailySessions(values.startAt, values.endAt)
    update("sessions", sessions)
    update(
      "serviceHours",
      sessions.length
        ? String(totalSessionHours(sessions))
        : scheduledHours(values.startAt, values.endAt, values.timezoneName)
    )
  }

  function saveSessions(nextSessions: ScheduleSessionForm[]) {
    const sortedSessions = [...nextSessions].sort((a, b) =>
      a.date.localeCompare(b.date)
    )
    const sessions = sortedSessions.length === 1 ? [] : sortedSessions
    update("sessions", sessions)
    if (sortedSessions.length === 1) {
      update("startAt", sortedSessions[0].startAt)
      update("endAt", sortedSessions[0].endAt)
      update("serviceHours", sortedSessions[0].serviceHours)
    } else if (sessions.length) {
      update("startAt", sessions[0].startAt)
      update("endAt", sessions[sessions.length - 1].endAt)
      update("serviceHours", String(totalSessionHours(sessions)))
    }
  }

  function updateSession(index: number, patch: Partial<ScheduleSessionForm>) {
    const previous = values.sessions[index]
    if (!previous) return
    const date = patch.date ?? previous.date
    const startAt = patch.startAt
      ? `${date}T${localTimePart(patch.startAt, "09:00")}`
      : patch.date
        ? `${date}T${localTimePart(previous.startAt, "09:00")}`
        : previous.startAt
    const endAt = patch.endAt
      ? `${date}T${localTimePart(patch.endAt, "17:00")}`
      : patch.date
        ? `${date}T${localTimePart(previous.endAt, "17:00")}`
        : previous.endAt
    const serviceHours =
      patch.serviceHours ??
      (hoursMatchDuration(
        previous.serviceHours,
        previous.startAt,
        previous.endAt,
        values.timezoneName
      )
        ? scheduledHours(startAt, endAt, values.timezoneName)
        : previous.serviceHours)
    const sessions = values.sessions.map((session, sessionIndex) =>
      sessionIndex === index
        ? { ...session, date, startAt, endAt, serviceHours }
        : session
    )
    saveSessions(sessions)
  }

  function toggleSharedSchedule(checked: boolean) {
    update("sessionsUseSameSchedule", checked)
    if (!checked || values.sessions.length === 0) return
    const first = values.sessions[0]
    const startTime = localTimePart(first.startAt, "09:00")
    const endTime = localTimePart(first.endAt, "17:00")
    const hours = first.serviceHours
    saveSessions(
      values.sessions.map((session) => ({
        ...session,
        startAt: `${session.date}T${startTime}`,
        endAt: `${session.date}T${endTime}`,
        serviceHours: hours,
      }))
    )
  }

  function updateSharedSchedule(
    field: "startAt" | "endAt" | "serviceHours",
    value: string
  ) {
    if (values.sessions.length === 0) return
    const nextSessions = values.sessions.map((session) => {
      const startAt =
        field === "startAt" ? `${session.date}T${value}` : session.startAt
      const endAt =
        field === "endAt" ? `${session.date}T${value}` : session.endAt
      const serviceHours =
        field === "serviceHours"
          ? value
          : hoursMatchDuration(
                session.serviceHours,
                session.startAt,
                session.endAt,
                values.timezoneName
              )
            ? scheduledHours(startAt, endAt, values.timezoneName)
            : session.serviceHours
      return { ...session, startAt, endAt, serviceHours }
    })
    saveSessions(nextSessions)
  }

  function addSession() {
    const lastSession = values.sessions[values.sessions.length - 1]
    if (!lastSession) return
    const nextDate = new Date(`${lastSession.date}T12:00:00`)
    nextDate.setDate(nextDate.getDate() + 1)
    const date = `${nextDate.getFullYear()}-${String(nextDate.getMonth() + 1).padStart(2, "0")}-${String(nextDate.getDate()).padStart(2, "0")}`
    const startTime = localTimePart(lastSession.startAt, "09:00")
    const endTime = localTimePart(lastSession.endAt, "17:00")
    const startAt = `${date}T${startTime}`
    const endAt = `${date}T${endTime}`
    const serviceHours = values.sessionsUseSameSchedule
      ? values.sessions[0].serviceHours
      : scheduledHours(startAt, endAt, values.timezoneName)
    saveSessions([...values.sessions, { date, startAt, endAt, serviceHours }])
  }

  return (
    <div className="grid gap-5 sm:grid-cols-2">
      <div className="space-y-2 sm:col-span-2">
        <Label htmlFor="event-time-zone">Event time zone</Label>
        <Select
          value={values.timezoneName}
          onValueChange={(value) => {
            const timeZone = value ?? "Asia/Thimphu"
            update("timezoneName", timeZone)
            const sessions = values.sessions.map((session) =>
              hoursMatchDuration(
                session.serviceHours,
                session.startAt,
                session.endAt,
                values.timezoneName
              )
                ? {
                    ...session,
                    serviceHours: scheduledHours(
                      session.startAt,
                      session.endAt,
                      timeZone
                    ),
                  }
                : session
            )
            if (usesDailySessions) update("sessions", sessions)
            update(
              "serviceHours",
              usesDailySessions
                ? String(totalSessionHours(sessions))
                : scheduledHours(values.startAt, values.endAt, timeZone)
            )
          }}
          items={EVENT_TIME_ZONES.map((timeZone) => ({
            value: timeZone,
            label: timeZone,
          }))}
        >
          <SelectTrigger
            id="event-time-zone"
            aria-invalid={Boolean(fieldErrors.timezoneName)}
            className="w-full bg-card"
          >
            <SelectValue />
          </SelectTrigger>
          <SelectContent searchable>
            {EVENT_TIME_ZONES.map((timeZone) => (
              <SelectItem key={timeZone} value={timeZone}>
                {timeZone}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        {fieldErrors.timezoneName && (
          <FieldError>{fieldErrors.timezoneName}</FieldError>
        )}
        <p className="text-xs text-muted-foreground">
          Start, end, and registration deadline times use this time zone. The
          times you enter are interpreted as local clock times in this zone.
        </p>
      </div>
      <div className="space-y-2">
        <Label htmlFor="event-start">
          Start date & time{" "}
          <span className="text-destructive" aria-hidden="true">
            *
          </span>
        </Label>
        <Calendar
          id="event-start"
          futureYears={1}
          value={localDatePart(values.startAt)}
          timeValue={localTimePart(values.startAt, "")}
          timeLabel="Start time"
          onValueChange={(date) =>
            updateSchedule(
              "startAt",
              date ? `${date}T${localTimePart(values.startAt, "09:00")}` : ""
            )
          }
          onTimeChange={(time) =>
            updateSchedule(
              "startAt",
              values.startAt ? `${localDatePart(values.startAt)}T${time}` : ""
            )
          }
          disabled={(date) => date < firstAllowedEventDate(values.timezoneName)}
          aria-invalid={Boolean(fieldErrors.startAt || fieldErrors.schedule)}
          aria-describedby={
            fieldErrors.startAt
              ? "event-start-error"
              : fieldErrors.schedule
                ? "event-schedule-error"
                : undefined
          }
        />
        {fieldErrors.startAt && (
          <FieldError id="event-start-error">{fieldErrors.startAt}</FieldError>
        )}
      </div>
      <div className="space-y-2">
        <Label htmlFor="event-end">
          End date & time{" "}
          <span className="text-destructive" aria-hidden="true">
            *
          </span>
        </Label>
        <Calendar
          id="event-end"
          futureYears={1}
          value={localDatePart(values.endAt)}
          timeValue={localTimePart(values.endAt, "")}
          timeLabel="End time"
          onValueChange={(date) =>
            updateSchedule(
              "endAt",
              date ? `${date}T${localTimePart(values.endAt, "10:00")}` : ""
            )
          }
          onTimeChange={(time) =>
            updateSchedule(
              "endAt",
              values.endAt ? `${localDatePart(values.endAt)}T${time}` : ""
            )
          }
          disabled={(date) => {
            const startDate = values.startAt
              ? new Date(`${localDatePart(values.startAt)}T00:00:00`)
              : firstAllowedEventDate(values.timezoneName)
            const minimumDate = new Date(
              firstAllowedEventDate(values.timezoneName)
            )
            if (startDate > minimumDate)
              minimumDate.setTime(startDate.getTime())
            return date < minimumDate
          }}
          aria-invalid={Boolean(fieldErrors.endAt || fieldErrors.schedule)}
          aria-describedby={
            fieldErrors.endAt
              ? "event-end-error"
              : fieldErrors.schedule
                ? "event-schedule-error"
                : undefined
          }
        />
        {fieldErrors.endAt && (
          <FieldError id="event-end-error">{fieldErrors.endAt}</FieldError>
        )}
      </div>
      {fieldErrors.schedule ? (
        <FieldError id="event-schedule-error" className="sm:col-span-2">
          {fieldErrors.schedule.replace(/^Schedule conflict\.\s*/i, "")}
        </FieldError>
      ) : context.checkingSchedule || context.scheduleUnavailable ? (
        <p
          role="status"
          className="text-sm text-muted-foreground sm:col-span-2"
        >
          {context.checkingSchedule
            ? "Checking schedule…"
            : "Couldn’t check the schedule. VMIS will check again when you submit."}
        </p>
      ) : null}
      {spansDates && (
        <div className="flex items-start gap-3 rounded-md border bg-card p-3 sm:col-span-2">
          <Checkbox
            id="event-overnight-session"
            checked={values.singleOvernightSession}
            onCheckedChange={(checked) =>
              toggleOvernightSession(checked === true)
            }
          />
          <div className="space-y-1">
            <Label htmlFor="event-overnight-session">
              Treat this as one overnight session
            </Label>
            <p className="text-xs text-muted-foreground">
              Choose this when the event runs continuously across midnight.
            </p>
          </div>
        </div>
      )}
      {usesDailySessions && (
        <div className="space-y-4 sm:col-span-2">
          <div className="space-y-3">
            <div>
              <h3 className="font-medium">Daily sessions</h3>
              <p className="text-sm text-muted-foreground">
                Choose the days your event runs. Credited volunteer hours can be
                lower than the session length.
              </p>
            </div>
            <div className="flex items-start gap-3 rounded-md border bg-card p-3">
              <Checkbox
                id="sessions-same-schedule"
                checked={values.sessionsUseSameSchedule}
                onCheckedChange={(checked) =>
                  toggleSharedSchedule(checked === true)
                }
              />
              <div className="space-y-1">
                <Label htmlFor="sessions-same-schedule">
                  Use the same times and credited hours each day
                </Label>
                <p className="text-xs text-muted-foreground">
                  Turning this on applies the first session’s times and hours to
                  every day.
                </p>
              </div>
            </div>
          </div>
          {values.sessionsUseSameSchedule && (
            <div className="grid gap-4 rounded-md border bg-card p-4 sm:grid-cols-3">
              <div className="space-y-2">
                <Label htmlFor="sessions-shared-start">Start time</Label>
                <Input
                  id="sessions-shared-start"
                  type="time"
                  value={localTimePart(
                    values.sessions[0]?.startAt ?? "",
                    "09:00"
                  )}
                  onChange={(event) =>
                    updateSharedSchedule("startAt", event.target.value)
                  }
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="sessions-shared-end">End time</Label>
                <Input
                  id="sessions-shared-end"
                  type="time"
                  value={localTimePart(
                    values.sessions[0]?.endAt ?? "",
                    "17:00"
                  )}
                  onChange={(event) =>
                    updateSharedSchedule("endAt", event.target.value)
                  }
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="sessions-shared-hours">Volunteer hours</Label>
                <Input
                  id="sessions-shared-hours"
                  type="number"
                  min="0.01"
                  step="0.01"
                  inputMode="decimal"
                  value={values.sessions[0]?.serviceHours ?? ""}
                  onChange={(event) =>
                    updateSharedSchedule("serviceHours", event.target.value)
                  }
                />
              </div>
            </div>
          )}
          <div className="space-y-3">
            {values.sessions.map((session, index) => (
              <section
                key={session.date + "-" + index}
                className="grid items-end gap-3 rounded-md border bg-card p-3 sm:grid-cols-[minmax(0,1fr)_auto]"
              >
                <div className="space-y-2">
                  <Label htmlFor={"session-" + index + "-date"}>
                    Session date
                  </Label>
                  <Calendar
                    id={"session-" + index + "-date"}
                    futureYears={1}
                    value={session.date}
                    onValueChange={(date) => updateSession(index, { date })}
                    disabled={(date) =>
                      date < firstAllowedEventDate(values.timezoneName) ||
                      values.sessions.some(
                        (other, otherIndex) =>
                          otherIndex !== index &&
                          other.date === localDateString(date)
                      )
                    }
                    helperText="Choose a session date"
                  />
                </div>
                {values.sessions.length > 1 && (
                  <Button
                    type="button"
                    variant="outline"
                    size="icon"
                    aria-label={"Remove session " + (index + 1)}
                    onClick={() =>
                      saveSessions(
                        values.sessions.filter(
                          (_, sessionIndex) => sessionIndex !== index
                        )
                      )
                    }
                  >
                    <Trash2 className="size-4" />
                  </Button>
                )}
                {!values.sessionsUseSameSchedule && (
                  <div className="grid gap-3 sm:col-span-2 sm:grid-cols-3">
                    <div className="space-y-2">
                      <Label htmlFor={"session-" + index + "-start"}>
                        Start time
                      </Label>
                      <Input
                        id={"session-" + index + "-start"}
                        type="time"
                        value={localTimePart(session.startAt, "09:00")}
                        onChange={(event) =>
                          updateSession(index, {
                            startAt: session.date + "T" + event.target.value,
                          })
                        }
                      />
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor={"session-" + index + "-end"}>
                        End time
                      </Label>
                      <Input
                        id={"session-" + index + "-end"}
                        type="time"
                        value={localTimePart(session.endAt, "17:00")}
                        onChange={(event) =>
                          updateSession(index, {
                            endAt: session.date + "T" + event.target.value,
                          })
                        }
                      />
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor={"session-" + index + "-hours"}>
                        Volunteer hours
                      </Label>
                      <Input
                        id={"session-" + index + "-hours"}
                        type="number"
                        min="0.01"
                        step="0.01"
                        inputMode="decimal"
                        value={session.serviceHours}
                        onChange={(event) =>
                          updateSession(index, {
                            serviceHours: event.target.value,
                          })
                        }
                      />
                    </div>
                  </div>
                )}
              </section>
            ))}
            <Button type="button" variant="outline" onClick={addSession}>
              <Plus className="size-4" />
              Add another day
            </Button>
          </div>
        </div>
      )}
      <div className="space-y-2 sm:col-span-2">
        <Label htmlFor="event-service-hours">
          Volunteer hours{" "}
          <span className="text-destructive" aria-hidden="true">
            *
          </span>
        </Label>
        <Input
          id="event-service-hours"
          type="number"
          min="0.01"
          step="0.01"
          inputMode="decimal"
          className="bg-card"
          value={values.serviceHours}
          onChange={(event) => update("serviceHours", event.target.value)}
          readOnly={usesDailySessions}
          aria-invalid={Boolean(fieldErrors.serviceHours)}
          aria-describedby={
            fieldErrors.serviceHours ? "event-service-hours-error" : undefined
          }
        />
        <p className="text-xs text-muted-foreground">
          {usesDailySessions
            ? "Total hours are the sum of the credited hours for each day."
            : "Defaults to the time between start and end. Adjust it to the hours credited to each volunteer confirmed Present; an 8-hour event can count as 7 volunteer hours."}
        </p>
        {fieldErrors.serviceHours && (
          <FieldError id="event-service-hours-error">
            {fieldErrors.serviceHours}
          </FieldError>
        )}
      </div>
      <div className="space-y-2 sm:col-span-2">
        <Label htmlFor="event-format">Participation format</Label>
        <Select
          value={values.participationFormat}
          onValueChange={(value) => {
            if (value === "HYBRID" && values.participationFormat !== "HYBRID") {
              update(
                "meetingLink",
                `${values.venueName}<p>${values.meetingLink}</p>`
              )
            }
            update(
              "participationFormat",
              (value ?? "IN_PERSON") as FormValues["participationFormat"]
            )
          }}
          items={[
            { value: "IN_PERSON", label: "In person" },
            { value: "VIRTUAL", label: "Virtual" },
            { value: "HYBRID", label: "Hybrid" },
          ]}
        >
          <SelectTrigger
            id="event-format"
            aria-invalid={Boolean(fieldErrors.participationFormat)}
            className="w-full bg-card"
          >
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="IN_PERSON">In person</SelectItem>
            <SelectItem value="VIRTUAL">Virtual</SelectItem>
            <SelectItem value="HYBRID">Hybrid</SelectItem>
          </SelectContent>
        </Select>
        {fieldErrors.participationFormat && (
          <FieldError>{fieldErrors.participationFormat}</FieldError>
        )}
      </div>
      {values.participationFormat === "IN_PERSON" && (
        <>
          <div className="space-y-2 sm:col-span-2">
            <Label id="venue-label" htmlFor="venue">
              Venue name or meeting point{" "}
              <span className="text-destructive" aria-hidden="true">
                *
              </span>
            </Label>
            <DescriptionEditor
              id="venue"
              labelId="venue-label"
              errorId="event-location-error"
              initialHtml={values.venueName}
              onChange={(html) => update("venueName", html)}
              invalid={Boolean(fieldErrors.location)}
              placeholder="Enter a venue name or meeting point"
            />
            <p className="text-right text-xs text-muted-foreground">
              {countWords(richTextToPlainText(values.venueName))}/
              {EVENT_VENUE_WORD_LIMIT} words
            </p>
          </div>
          {fieldErrors.location && (
            <div className="sm:col-span-2">
              <FieldError id="event-location-error">
                {fieldErrors.location}
              </FieldError>
            </div>
          )}
        </>
      )}
      {values.participationFormat !== "IN_PERSON" && (
        <>
          <div className="space-y-2 sm:col-span-2">
            <Label id="event-meeting-link-label" htmlFor="event-meeting-link">
              {values.participationFormat === "HYBRID"
                ? "Venue and meeting link"
                : "Meeting invitation or link"}{" "}
              <span className="text-destructive" aria-hidden="true">
                *
              </span>
            </Label>
            <DescriptionEditor
              id="event-meeting-link"
              labelId="event-meeting-link-label"
              errorId="event-meeting-link-error"
              initialHtml={values.meetingLink}
              onChange={(html) => update("meetingLink", html)}
              invalid={Boolean(fieldErrors.meetingLink || fieldErrors.location)}
              placeholder={
                values.participationFormat === "HYBRID"
                  ? "Enter the venue and meeting link"
                  : "Paste the meeting link or the full invitation message"
              }
            />
            <p
              id="event-meeting-link-help"
              className="text-xs text-muted-foreground"
            >
              {values.participationFormat === "HYBRID"
                ? "The venue is visible to volunteers. The meeting link is available to registered volunteers."
                : "VMIS saves the meeting link and identifies the platform."}
            </p>
            {meetingPreview && (
              <div className="overflow-hidden rounded-lg border bg-card">
                <div className="flex items-center gap-3 p-3">
                  <div className="flex size-12 shrink-0 items-center justify-center rounded-md bg-primary/10 text-sm font-semibold text-primary">
                    {meetingPreview.platform === "GOOGLE_MEET"
                      ? "M"
                      : meetingPreview.platform === "ZOOM"
                        ? "Z"
                        : "↗"}
                  </div>
                  <div className="min-w-0">
                    <p className="font-medium">
                      {meetingPreview.platform === "GOOGLE_MEET"
                        ? "Google Meet"
                        : meetingPreview.platform === "ZOOM"
                          ? "Zoom"
                          : meetingPreview.platformName}
                    </p>
                    <p className="truncate text-sm text-muted-foreground">
                      {meetingPreview.domain}
                    </p>
                  </div>
                </div>
                <div className="border-t bg-muted/30 px-3 py-2 text-sm text-muted-foreground">
                  {values.title || "Online event"} · Meeting link ready
                </div>
              </div>
            )}
            {fieldErrors.meetingLink && (
              <FieldError id="event-meeting-link-error">
                {fieldErrors.meetingLink}
              </FieldError>
            )}
            {values.participationFormat === "HYBRID" &&
              fieldErrors.location && (
                <FieldError id="event-location-error">
                  {fieldErrors.location}
                </FieldError>
              )}
          </div>
        </>
      )}
    </div>
  )
}
