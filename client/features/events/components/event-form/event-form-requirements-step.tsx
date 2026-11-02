"use client"

import { Button } from "@/components/ui/button"
import { Calendar } from "@/components/ui/calendar"
import { Checkbox } from "@/components/ui/checkbox"
import { FieldError } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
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
    toggleId,
  } = context
  return (
    <div className="space-y-5">
      <div className="grid gap-5 sm:grid-cols-2">
        <div className="space-y-2">
          <Label htmlFor="event-capacity">Number of volunteers needed *</Label>
          <Input
            id="event-capacity"
            aria-invalid={Boolean(fieldErrors.capacity)}
            aria-describedby={
              fieldErrors.capacity ? "event-capacity-error" : undefined
            }
            type="number"
            min={1}
            max={50000}
            value={values.capacity}
            onChange={(event) => update("capacity", event.target.value)}
            placeholder="Enter volunteer capacity"
            className="bg-card"
          />
          {fieldErrors.capacity && (
            <FieldError id="event-capacity-error">
              {fieldErrors.capacity}
            </FieldError>
          )}
        </div>
        <div className="space-y-2">
          <Label htmlFor="registration-deadline">
            Registration deadline <span aria-hidden="true">*</span>
          </Label>
          <Calendar
            id="registration-deadline"
            value={localDatePart(values.registrationClosesAt)}
            timeValue={localTimePart(values.registrationClosesAt, "")}
            timeLabel="Registration deadline time"
            onValueChange={(date) =>
              update(
                "registrationClosesAt",
                date
                  ? `${date}T${localTimePart(
                      values.registrationClosesAt,
                      values.startAt && localDatePart(values.startAt) === date
                        ? localTimePart(values.startAt, "17:00")
                        : "17:00"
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
            disabled={(date) =>
              Boolean(
                values.startAt &&
                localDatePart(values.startAt) < localDateString(date)
              )
            }
            aria-invalid={Boolean(fieldErrors.registrationClosesAt)}
            aria-describedby={
              fieldErrors.registrationClosesAt
                ? "registration-deadline-error"
                : undefined
            }
          />
          {fieldErrors.registrationClosesAt && (
            <FieldError id="registration-deadline-error">
              {fieldErrors.registrationClosesAt}
            </FieldError>
          )}
        </div>
      </div>
      <div className="flex items-center justify-between rounded-lg border px-4 py-3">
        <div>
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
            <Label htmlFor="min-age">Minimum age</Label>
            <Input
              id="min-age"
              aria-invalid={Boolean(fieldErrors.minAge)}
              aria-describedby={
                fieldErrors.minAge ? "min-age-error" : undefined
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
              aria-invalid={Boolean(fieldErrors.maxAge)}
              aria-describedby={
                fieldErrors.maxAge ? "max-age-error" : undefined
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
        </div>
      )}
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
          ]}
        >
          <SelectTrigger id="gender-eligibility" className="w-full bg-card">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="ALL">All genders</SelectItem>
            <SelectItem value="FEMALE">Female</SelectItem>
            <SelectItem value="MALE">Male</SelectItem>
            <SelectItem value="OTHER">Other</SelectItem>
          </SelectContent>
        </Select>
      </div>
      <div className="space-y-4 rounded-lg border px-4 py-3">
        <div className="flex items-center justify-between">
          <div>
            <Label htmlFor="allowance">Volunteer allowance</Label>
            <p className="text-xs text-muted-foreground">
              Enable if volunteers will receive an allowance.
            </p>
          </div>
          <Switch
            id="allowance"
            checked={values.allowance}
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
                Allowance amount (Nu.) <span aria-hidden="true">*</span>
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
                Payment basis <span aria-hidden="true">*</span>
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
          <div className="grid gap-2 sm:grid-cols-2">
            {options.data.skills.map((item) => (
              <label
                key={item.id}
                className="flex items-center gap-2 rounded-md border px-3 py-2 text-sm"
              >
                <Checkbox
                  checked={values.skillIds.includes(item.id)}
                  onCheckedChange={(checked) =>
                    toggleId("skillIds", item.id, checked === true)
                  }
                />
                {item.name}
              </label>
            ))}
          </div>
        ) : (
          <p className="rounded-lg border p-3 text-sm text-muted-foreground">
            {options.isPending
              ? "Loading skills…"
              : "No active skills are available."}
          </p>
        )}
      </div>
    </div>
  )
}
