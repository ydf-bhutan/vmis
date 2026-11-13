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
import { countWords, richTextToPlainText } from "@/lib/description"
import { EVENT_VENUE_WORD_LIMIT } from "@/features/events/lib/event-rich-text-limits"
import { localDateTimeToIso } from "@/features/events/lib/event-time"
import type { FormValues } from "./event-form-types"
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

  function updateSchedule(field: "startAt" | "endAt", value: string) {
    const startAt = field === "startAt" ? value : values.startAt
    const endAt = field === "endAt" ? value : values.endAt
    update(field, value)
    update("serviceHours", scheduledHours(startAt, endAt, values.timezoneName))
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
            update(
              "serviceHours",
              scheduledHours(values.startAt, values.endAt, timeZone)
            )
          }}
          items={EVENT_TIME_ZONES.map((timeZone) => ({
            value: timeZone,
            label: timeZone,
          }))}
        >
          <SelectTrigger id="event-time-zone" className="w-full bg-card">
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
          aria-invalid={Boolean(fieldErrors.startAt)}
          aria-describedby={
            fieldErrors.startAt ? "event-start-error" : undefined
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
          aria-invalid={Boolean(fieldErrors.endAt)}
          aria-describedby={fieldErrors.endAt ? "event-end-error" : undefined}
        />
        {fieldErrors.endAt && (
          <FieldError id="event-end-error">{fieldErrors.endAt}</FieldError>
        )}
      </div>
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
          aria-invalid={Boolean(fieldErrors.serviceHours)}
          aria-describedby={
            fieldErrors.serviceHours ? "event-service-hours-error" : undefined
          }
        />
        <p className="text-xs text-muted-foreground">
          Defaults to the time between start and end. Adjust it to the hours
          credited to each volunteer confirmed Present; an 8-hour event can
          count as 7 volunteer hours.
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
          onValueChange={(value) =>
            update(
              "participationFormat",
              (value ?? "IN_PERSON") as FormValues["participationFormat"]
            )
          }
          items={[
            { value: "IN_PERSON", label: "In person" },
            { value: "VIRTUAL", label: "Virtual" },
            { value: "HYBRID", label: "Hybrid" },
          ]}
        >
          <SelectTrigger id="event-format" className="w-full bg-card">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="IN_PERSON">In person</SelectItem>
            <SelectItem value="VIRTUAL">Virtual</SelectItem>
            <SelectItem value="HYBRID">Hybrid</SelectItem>
          </SelectContent>
        </Select>
      </div>
      {values.participationFormat !== "VIRTUAL" && (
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
    </div>
  )
}
