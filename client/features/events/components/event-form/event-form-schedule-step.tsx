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
import { countWords, richTextToPlainText } from "@/lib/description"
import { EVENT_VENUE_WORD_LIMIT } from "@/features/events/lib/event-rich-text-limits"
import type { FormValues } from "./event-form-types"
import type { EventFormStepContext } from "./event-form-step-context"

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
  return (
    <div className="grid gap-5 sm:grid-cols-2">
      <div className="space-y-2 sm:col-span-2">
        <Label htmlFor="event-time-zone">Event time zone</Label>
        <Select
          value={values.timezoneName}
          onValueChange={(value) =>
            update("timezoneName", value ?? "Asia/Thimphu")
          }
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
            update(
              "startAt",
              date ? `${date}T${localTimePart(values.startAt, "09:00")}` : ""
            )
          }
          onTimeChange={(time) =>
            update(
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
            update(
              "endAt",
              date ? `${date}T${localTimePart(values.endAt, "10:00")}` : ""
            )
          }
          onTimeChange={(time) =>
            update(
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
