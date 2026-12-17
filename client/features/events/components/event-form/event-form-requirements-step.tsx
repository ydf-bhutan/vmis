"use client"

import { X } from "lucide-react"
import { EmptyState } from "@/components/empty-state"
import { Button } from "@/components/ui/button"
import { Calendar } from "@/components/ui/calendar"
import {
  Combobox,
  ComboboxContent,
  ComboboxEmpty,
  ComboboxInput,
  ComboboxItem,
  ComboboxList,
} from "@/components/ui/combobox"
import { FieldError } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Switch } from "@/components/ui/switch"
import type { EventFormStepContext } from "./event-form-step-context"
import type { FormValues } from "./event-form-types"
import type { EventInput } from "@/features/events/api/events-api"
import { dateTimeInputInZone } from "@/features/events/lib/event-time"

export function EventFormRequirementsStep({
  context,
}: {
  context: EventFormStepContext
}) {
  const {
    values,
    fieldErrors,
    update,
    options,
    localDatePart,
    localTimePart,
    localDateString,
  } = context
  // Registration closes between now and the event start, in the event's zone.
  const nowLocal = dateTimeInputInZone(
    new Date().toISOString(),
    values.timezoneName
  )
  const today = nowLocal.slice(0, 10)
  const nowTime = nowLocal.slice(11, 16)
  const startDay = values.startAt ? localDatePart(values.startAt) : ""
  const startTime = values.startAt ? localTimePart(values.startAt, "") : ""
  const deadlineDay = localDatePart(values.registrationClosesAt)
  const deadlineHint = values.startAt
    ? `Choose a time from now until the event starts (${new Date(
        `${values.startAt}:00`
      ).toLocaleString("en-GB", {
        day: "numeric",
        month: "short",
        year: "numeric",
        hour: "numeric",
        minute: "2-digit",
        hour12: true,
      })}).`
    : "Choose a time from now until the event starts."
  function defaultDeadlineTime(date: string) {
    let time = "17:00"
    if (date === today && time <= nowTime) {
      const hour = Number(nowTime.slice(0, 2)) + 1
      time = hour > 23 ? "23:59" : `${String(hour).padStart(2, "0")}:00`
    }
    if (date === startDay && startTime && time > startTime) time = startTime
    return time
  }
  const skillOptions = options.data?.skills ?? []
  const selectedSkills = skillOptions.filter((item) =>
    values.skillIds.includes(item.id)
  )
  return (
    <div className="space-y-5">
      <div className="grid gap-5 sm:grid-cols-2">
        <div className="space-y-2">
          <Label htmlFor="event-capacity">Number of volunteers needed</Label>
          <Input
            id="event-capacity"
            aria-invalid={Boolean(fieldErrors.capacity)}
            aria-describedby={
              fieldErrors.capacity ? "event-capacity-error" : undefined
            }
            type="number"
            min={1}
            max={50000}
            disabled={values.capacity === ""}
            value={values.capacity === "0" ? "" : values.capacity}
            onChange={(event) => update("capacity", event.target.value || "0")}
            placeholder={
              values.capacity === "" ? "Unlimited" : "Enter volunteer capacity"
            }
            className="bg-card"
          />
          {fieldErrors.capacity && (
            <FieldError id="event-capacity-error">
              {fieldErrors.capacity}
            </FieldError>
          )}
          <div className="flex items-center gap-2 pt-1">
            <Switch
              id="event-capacity-limit"
              checked={values.capacity === ""}
              onCheckedChange={(checked) =>
                update("capacity", checked ? "" : "0")
              }
            />
            <Label
              htmlFor="event-capacity-limit"
              className="text-sm font-normal text-muted-foreground"
            >
              Unlimited volunteers
            </Label>
          </div>
        </div>
        <div className="space-y-2">
          <Label htmlFor="registration-deadline">
            Registration deadline{" "}
            <span className="text-destructive" aria-hidden="true">
              *
            </span>
          </Label>
          <Calendar
            id="registration-deadline"
            futureYears={1}
            value={localDatePart(values.registrationClosesAt)}
            timeValue={localTimePart(values.registrationClosesAt, "")}
            timeLabel="Registration deadline time"
            onValueChange={(date) =>
              update(
                "registrationClosesAt",
                date
                  ? `${date}T${localTimePart(
                      values.registrationClosesAt,
                      defaultDeadlineTime(date)
                    )}`
                  : ""
              )
            }
            onTimeChange={(time) =>
              update(
                "registrationClosesAt",
                values.registrationClosesAt
                  ? `${localDatePart(values.registrationClosesAt)}T${time}`
                  : ""
              )
            }
            disabled={(date) => {
              const day = localDateString(date)
              return day < today || Boolean(startDay && day > startDay)
            }}
            timeMin={deadlineDay === today ? nowTime : undefined}
            timeMax={deadlineDay === startDay ? startTime : undefined}
            aria-invalid={Boolean(fieldErrors.registrationClosesAt)}
            aria-describedby={
              fieldErrors.registrationClosesAt
                ? "registration-deadline-hint registration-deadline-error"
                : "registration-deadline-hint"
            }
          />
          <p
            id="registration-deadline-hint"
            className="text-xs text-muted-foreground"
          >
            {deadlineHint}
          </p>
          {fieldErrors.registrationClosesAt && (
            <FieldError id="registration-deadline-error">
              {fieldErrors.registrationClosesAt}
            </FieldError>
          )}
        </div>
      </div>
      <div className="space-y-4 rounded-lg border bg-card px-4 py-3">
        <div className="flex items-center justify-between">
          <div className="space-y-0.5">
            <Label htmlFor="age-eligibility">Age eligibility</Label>
            <p className="text-xs text-muted-foreground">
              Set optional age limits for participants.
            </p>
          </div>
          <Switch
            id="age-eligibility"
            checked={values.ageEnabled}
            onCheckedChange={(checked) => update("ageEnabled", checked)}
          />
        </div>
        {values.ageEnabled && (
          <div className="grid gap-5 sm:grid-cols-2">
            <div className="space-y-2">
              <Label htmlFor="min-age">
                Minimum age{" "}
                <span className="text-destructive" aria-hidden="true">
                  *
                </span>
              </Label>
              <Input
                id="min-age"
                aria-invalid={Boolean(
                  fieldErrors.minAge || fieldErrors.ageEligibility
                )}
                aria-describedby={
                  fieldErrors.minAge
                    ? "min-age-error"
                    : fieldErrors.ageEligibility
                      ? "age-eligibility-error"
                      : undefined
                }
                type="number"
                min={0}
                max={120}
                value={values.minAge}
                onChange={(event) => update("minAge", event.target.value)}
                className="bg-card"
              />
              {fieldErrors.minAge && (
                <FieldError id="min-age-error">{fieldErrors.minAge}</FieldError>
              )}
            </div>
            <div className="space-y-2">
              <Label htmlFor="max-age">Maximum age</Label>
              <Input
                id="max-age"
                aria-invalid={Boolean(
                  fieldErrors.maxAge || fieldErrors.ageEligibility
                )}
                aria-describedby={
                  fieldErrors.maxAge
                    ? "max-age-error"
                    : fieldErrors.ageEligibility
                      ? "age-eligibility-error"
                      : undefined
                }
                type="number"
                min={0}
                max={120}
                value={values.maxAge}
                onChange={(event) => update("maxAge", event.target.value)}
                className="bg-card"
              />
              {fieldErrors.maxAge && (
                <FieldError id="max-age-error">{fieldErrors.maxAge}</FieldError>
              )}
            </div>
            {fieldErrors.ageEligibility && (
              <FieldError id="age-eligibility-error" className="sm:col-span-2">
                {fieldErrors.ageEligibility}
              </FieldError>
            )}
          </div>
        )}
      </div>
      <div className="space-y-2">
        <Label htmlFor="gender-eligibility">Gender eligibility</Label>
        <Select
          value={values.gender}
          onValueChange={(value) =>
            update("gender", (value ?? "ALL") as FormValues["gender"])
          }
          items={[
            { value: "ALL", label: "All genders" },
            { value: "FEMALE", label: "Female" },
            { value: "MALE", label: "Male" },
            { value: "OTHER", label: "Other" },
            { value: "PREFER_NOT_TO_SAY", label: "Prefer not to say" },
          ]}
        >
          <SelectTrigger
            id="gender-eligibility"
            aria-invalid={Boolean(fieldErrors.gender)}
            className="w-full bg-card"
          >
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="ALL">All genders</SelectItem>
            <SelectItem value="FEMALE">Female</SelectItem>
            <SelectItem value="MALE">Male</SelectItem>
            <SelectItem value="OTHER">Other</SelectItem>
            <SelectItem value="PREFER_NOT_TO_SAY">Prefer not to say</SelectItem>
          </SelectContent>
        </Select>
        {fieldErrors.gender && <FieldError>{fieldErrors.gender}</FieldError>}
      </div>
      <div className="space-y-4 rounded-lg border bg-card px-4 py-3">
        <div className="flex items-center justify-between">
          <div className="space-y-0.5">
            <Label htmlFor="allowance">Volunteer allowance</Label>
            <p className="text-xs text-muted-foreground">
              Enable if volunteers will receive an allowance.
            </p>
          </div>
          <Switch
            id="allowance"
            checked={values.allowance}
            aria-invalid={Boolean(fieldErrors.allowance)}
            aria-describedby={
              fieldErrors.allowance ? "allowance-error" : undefined
            }
            onCheckedChange={(checked) => {
              update("allowance", checked)
              if (!checked) {
                update("allowanceAmount", "")
                update("allowancePaymentBasis", null)
              }
            }}
          />
        </div>
        {values.allowance && (
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-2">
              <Label htmlFor="allowance-amount">
                Allowance amount (Nu.){" "}
                <span className="text-destructive" aria-hidden="true">
                  *
                </span>
              </Label>
              <Input
                id="allowance-amount"
                type="number"
                min={0.01}
                max={99999999.99}
                step={0.01}
                value={values.allowanceAmount}
                onChange={(event) =>
                  update("allowanceAmount", event.target.value)
                }
                placeholder="Enter the amount each volunteer will receive."
                aria-invalid={Boolean(fieldErrors.allowanceAmount)}
                aria-describedby={
                  fieldErrors.allowanceAmount
                    ? "allowance-amount-error"
                    : undefined
                }
                className="bg-card"
              />
              {fieldErrors.allowanceAmount && (
                <FieldError id="allowance-amount-error">
                  {fieldErrors.allowanceAmount}
                </FieldError>
              )}
            </div>
            <div className="space-y-2">
              <Label htmlFor="allowance-payment-basis">
                Payment basis{" "}
                <span className="text-destructive" aria-hidden="true">
                  *
                </span>
              </Label>
              <Select
                value={values.allowancePaymentBasis}
                onValueChange={(value) =>
                  update(
                    "allowancePaymentBasis",
                    (value ?? null) as EventInput["allowance_payment_basis"]
                  )
                }
                items={[
                  { value: "FIXED_AMOUNT", label: "Fixed amount" },
                  { value: "PER_DAY", label: "Per day" },
                  { value: "PER_HOUR", label: "Per hour" },
                ]}
              >
                <SelectTrigger
                  id="allowance-payment-basis"
                  aria-invalid={Boolean(fieldErrors.allowancePaymentBasis)}
                  aria-describedby={
                    fieldErrors.allowancePaymentBasis
                      ? "allowance-payment-basis-error"
                      : undefined
                  }
                  className="w-full bg-card"
                >
                  <SelectValue placeholder="Select fixed amount, per day, or per hour" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="FIXED_AMOUNT">Fixed amount</SelectItem>
                  <SelectItem value="PER_DAY">Per day</SelectItem>
                  <SelectItem value="PER_HOUR">Per hour</SelectItem>
                </SelectContent>
              </Select>
              {fieldErrors.allowancePaymentBasis && (
                <FieldError id="allowance-payment-basis-error">
                  {fieldErrors.allowancePaymentBasis}
                </FieldError>
              )}
            </div>
          </div>
        )}
      </div>
      {fieldErrors.allowance && (
        <FieldError id="allowance-error">{fieldErrors.allowance}</FieldError>
      )}
      <div className="space-y-2">
        <Label>Required skills</Label>
        <p className="text-xs text-muted-foreground">
          Select any skills volunteers should have. Leave blank if none are
          required.
        </p>
        {options.isError || options.data?.failedCatalogs.includes("skills") ? (
          <p role="alert" className="text-sm text-destructive">
            Could not load skills.{" "}
            <Button
              type="button"
              size="sm"
              variant="ghost"
              onClick={() => void options.refetch()}
              className="h-auto p-0"
            >
              Retry
            </Button>
          </p>
        ) : options.data?.skills.length ? (
          <Combobox
            multiple
            items={skillOptions}
            value={selectedSkills}
            onValueChange={(selected) => {
              const available = new Set(skillOptions.map((item) => item.id))
              update("skillIds", [
                ...values.skillIds.filter((id) => !available.has(id)),
                ...selected.map((item) => item.id),
              ])
            }}
            itemToStringLabel={(item) => item.name}
            itemToStringValue={(item) => item.id}
            isItemEqualToValue={(item, value) => item.id === value.id}
            autoHighlight
            filter={(item, query) =>
              item.name
                .toLocaleLowerCase()
                .includes(query.trim().toLocaleLowerCase())
            }
          >
            <ComboboxInput
              id="required-skills-search"
              placeholder="Select or search skills"
              aria-label="Required skills"
              className="w-full bg-card"
            />
            <ComboboxContent className="max-w-[calc(100vw-2rem)]">
              <ComboboxEmpty>No skills match your search.</ComboboxEmpty>
              <ComboboxList>
                {(item) => (
                  <ComboboxItem key={item.id} value={item}>
                    {item.name}
                  </ComboboxItem>
                )}
              </ComboboxList>
            </ComboboxContent>
            {values.skillIds.length > 0 && (
              <div
                className="flex flex-wrap items-center gap-2 pt-1"
                aria-label="Selected skills"
              >
                {values.skillIds.map((id) => {
                  const item = skillOptions.find((row) => row.id === id)
                  const name = item?.name ?? "Unavailable skill"
                  return (
                    <Button
                      key={id}
                      type="button"
                      variant="secondary"
                      size="sm"
                      aria-label={`Remove ${name}`}
                      onClick={() =>
                        update(
                          "skillIds",
                          values.skillIds.filter((value) => value !== id)
                        )
                      }
                      className="h-7 max-w-full gap-1 px-2 hover:bg-accent hover:text-accent-foreground"
                    >
                      <span className="truncate">{name}</span>
                      <X aria-hidden="true" className="size-3.5 shrink-0" />
                    </Button>
                  )
                })}
                {values.skillIds.length > 1 && (
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    onClick={() => update("skillIds", [])}
                    className="h-7 px-2 text-xs text-muted-foreground"
                  >
                    Clear all
                  </Button>
                )}
              </div>
            )}
          </Combobox>
        ) : options.isPending ? (
          <div
            role="status"
            aria-label="Loading skills"
            aria-busy="true"
            className="space-y-2"
          >
            <Skeleton className="h-10 w-full" />
            <Skeleton className="h-8 w-2/3" />
          </div>
        ) : (
          <EmptyState
            title="No active skills available"
            description="There are currently no active skills to select for this event."
            className="flex-none gap-2 p-4 py-5 sm:py-5 [&_[data-slot=empty-header]]:gap-1 [&_[data-slot=empty-icon]]:mb-0"
          />
        )}
        {fieldErrors.skillIds && (
          <FieldError>{fieldErrors.skillIds}</FieldError>
        )}
      </div>
    </div>
  )
}
