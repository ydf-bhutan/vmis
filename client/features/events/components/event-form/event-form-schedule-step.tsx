"use client"

import { Calendar } from "@/components/ui/calendar"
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
import { richTextToPlainText } from "@/lib/description"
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
      <div className="space-y-2">
        <Label htmlFor="event-start">
          Start date & time <span aria-hidden="true">*</span>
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
          disabled={(date) => date < firstAllowedEventDate()}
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
          End date & time <span aria-hidden="true">*</span>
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
              : firstAllowedEventDate()
            const minimumDate = new Date(firstAllowedEventDate())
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
              Venue name or meeting point *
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
              {richTextToPlainText(values.venueName).length}/255 characters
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
