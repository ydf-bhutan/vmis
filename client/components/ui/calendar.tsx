"use client"

import { useMemo, useState } from "react"
import { Popover } from "@base-ui/react/popover"
import { CalendarDays, ChevronLeft, ChevronRight } from "lucide-react"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { cn } from "cn"

type CalendarProps = {
  id?: string
  value: string
  onValueChange: (value: string) => void
  onManualError?: (message: string | undefined) => void
  disabled?: (date: Date) => boolean
  timeValue?: string
  onTimeChange?: (value: string) => void
  timeLabel?: string
  /** Earliest and latest time (HH:mm) the time box accepts. */
  timeMin?: string
  timeMax?: string
  "aria-invalid"?: boolean
  "aria-describedby"?: string
  placeholder?: string
  triggerLabel?: string
  helperText?: string
  autoComplete?: string
  futureYears?: number
}

const weekdays = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]
const monthNames = Array.from({ length: 12 }, (_, month) =>
  new Date(2020, month, 1).toLocaleDateString("en", { month: "long" })
)

function dateToIso(date: Date) {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, "0")
  const day = String(date.getDate()).padStart(2, "0")
  return `${year}-${month}-${day}`
}

function formatDate(value: string) {
  if (!value) return ""
  const [year, month, day] = value.split("-").map(Number)
  return `${String(day).padStart(2, "0")}/${String(month).padStart(2, "0")}/${year}`
}

function maskDate(value: string) {
  const digits = value.replace(/\D/g, "").slice(0, 8)
  if (digits.length <= 2) return digits
  if (digits.length <= 4) return `${digits.slice(0, 2)}/${digits.slice(2)}`
  return `${digits.slice(0, 2)}/${digits.slice(2, 4)}/${digits.slice(4)}`
}

function parseDate(value: string): string | undefined {
  const match = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(value)
  if (!match) return undefined
  const [, dayText, monthText, yearText] = match
  const day = Number(dayText)
  const month = Number(monthText)
  const year = Number(yearText)
  const date = new Date(year, month - 1, day)
  if (
    date.getFullYear() !== year ||
    date.getMonth() !== month - 1 ||
    date.getDate() !== day
  ) {
    return undefined
  }
  return dateToIso(date)
}

function formatTime(value: string) {
  if (!value) return ""
  const [hourText, minute] = value.split(":")
  const hour = Number(hourText)
  return `${String(hour % 12 || 12).padStart(2, "0")}:${minute} ${hour >= 12 ? "PM" : "AM"}`
}

export function Calendar({
  id,
  value,
  onValueChange,
  onManualError,
  disabled,
  timeValue,
  onTimeChange,
  timeLabel = "Select time",
  timeMin,
  timeMax,
  "aria-invalid": ariaInvalid,
  "aria-describedby": ariaDescribedBy,
  placeholder = "DD/MM/YYYY",
  triggerLabel = "Open date calendar",
  helperText = "Choose a date",
  autoComplete = "off",
  futureYears = 0,
}: CalendarProps) {
  const [open, setOpen] = useState(false)
  const [draft, setDraft] = useState<string | null>(null)
  const displayedDraft = draft ?? formatDate(value)
  const selectedDate = value ? new Date(`${value}T00:00:00`) : new Date()
  const [month, setMonth] = useState(
    () => new Date(selectedDate.getFullYear(), selectedDate.getMonth(), 1)
  )

  const days = useMemo(() => {
    const firstDay = new Date(month.getFullYear(), month.getMonth(), 1)
    const offset = (firstDay.getDay() + 6) % 7
    const firstCell = new Date(firstDay)
    firstCell.setDate(firstDay.getDate() - offset)
    return Array.from({ length: 42 }, (_, index) => {
      const date = new Date(firstCell)
      date.setDate(firstCell.getDate() + index)
      return date
    })
  }, [month])

  function selectDate(date: Date) {
    const isoDate = dateToIso(date)
    onValueChange(isoDate)
    setDraft(null)
    onManualError?.(undefined)
    if (!onTimeChange) setOpen(false)
  }

  function updateDraft(
    rawValue: string,
    input: HTMLInputElement,
    selectionStart: number | null
  ) {
    const digitsBeforeCursor = rawValue
      .slice(0, selectionStart ?? rawValue.length)
      .replace(/\D/g, "").length
    const nextDraft = maskDate(rawValue)
    setDraft(nextDraft)
    onManualError?.(undefined)
    const parsed = parseDate(nextDraft)
    onValueChange(parsed ?? "")

    const nextCursor = Math.min(
      nextDraft.length,
      digitsBeforeCursor +
        Number(digitsBeforeCursor > 2) +
        Number(digitsBeforeCursor > 4)
    )
    requestAnimationFrame(() => {
      if (document.activeElement === input)
        input.setSelectionRange(nextCursor, nextCursor)
    })
  }

  function validateDraft() {
    if (!displayedDraft) {
      onManualError?.(undefined)
      return
    }
    const parsed = parseDate(displayedDraft)
    if (!parsed) {
      onManualError?.("Enter a real date in DD/MM/YYYY format.")
      return
    }
    const date = new Date(`${parsed}T00:00:00`)
    if (disabled?.(date)) {
      onManualError?.("Date of birth must be in the past.")
      onValueChange("")
      return
    }
    onValueChange(parsed)
    setDraft(null)
    onManualError?.(undefined)
  }

  const currentYear = new Date().getFullYear()
  const extraYears = Math.max(0, Math.floor(futureYears))
  const years = Array.from(
    { length: 121 + extraYears },
    (_, index) => currentYear + extraYears - index
  )
  const hasTimePicker = onTimeChange !== undefined

  return (
    <div className={cn("flex w-full min-w-0", hasTimePicker && "block")}>
      {!hasTimePicker && (
        <Input
          id={id}
          type="text"
          inputMode="numeric"
          autoComplete={autoComplete}
          maxLength={10}
          placeholder={placeholder}
          value={displayedDraft}
          onChange={(event) =>
            updateDraft(
              event.currentTarget.value,
              event.currentTarget,
              event.currentTarget.selectionStart
            )
          }
          onBlur={validateDraft}
          aria-invalid={ariaInvalid}
          aria-describedby={ariaDescribedBy}
          className="min-w-0 flex-1 shrink rounded-e-none bg-card focus-visible:z-10"
        />
      )}
      <Popover.Root
        open={open}
        onOpenChange={(nextOpen) => {
          setOpen(nextOpen)
          if (nextOpen) {
            const typedDate = parseDate(displayedDraft)
            const dateToShow = typedDate
              ? new Date(`${typedDate}T00:00:00`)
              : value
                ? new Date(`${value}T00:00:00`)
                : new Date()
            setMonth(
              new Date(dateToShow.getFullYear(), dateToShow.getMonth(), 1)
            )
          }
        }}
      >
        <Popover.Trigger
          type="button"
          render={
            <Button
              variant="outline"
              size={hasTimePicker ? "default" : "icon"}
            />
          }
          aria-label={triggerLabel}
          aria-invalid={ariaInvalid}
          className={cn(
            "bg-card text-muted-foreground focus-visible:z-10",
            hasTimePicker
              ? "w-full justify-between"
              : "rounded-s-none border-s-0",
            ariaInvalid && "border-destructive"
          )}
        >
          {hasTimePicker && (
            <span className={cn(!value && "text-muted-foreground")}>
              {value
                ? `${formatDate(value)}${timeValue ? `, ${formatTime(timeValue)}` : ""}`
                : "Select date and time"}
            </span>
          )}
          <CalendarDays className="size-4" />
        </Popover.Trigger>
        <Popover.Portal>
          <Popover.Positioner sideOffset={6} className="z-50 outline-none">
            <Popover.Popup className="max-h-(--available-height) w-84 max-w-[min(var(--available-width),calc(100vw-1rem))] overflow-y-auto overscroll-contain rounded-lg border border-border bg-popover p-2 text-popover-foreground shadow-lg outline-none motion-reduce:animate-none data-open:animate-in data-open:fade-in-0 data-open:zoom-in-95 data-closed:animate-out data-closed:fade-out-0 data-closed:zoom-out-95">
              <div className="mb-3 flex items-center justify-between gap-1">
                <Button
                  type="button"
                  variant="ghost"
                  size="icon-sm"
                  aria-label="Previous month"
                  onClick={() =>
                    setMonth(
                      (current) =>
                        new Date(
                          current.getFullYear(),
                          current.getMonth() - 1,
                          1
                        )
                    )
                  }
                >
                  <ChevronLeft />
                </Button>
                <Select
                  value={String(month.getMonth())}
                  items={monthNames.map((name, index) => ({
                    value: String(index),
                    label: name,
                  }))}
                  onValueChange={(nextMonth) => {
                    if (typeof nextMonth === "string") {
                      setMonth(
                        (current) =>
                          new Date(current.getFullYear(), Number(nextMonth), 1)
                      )
                    }
                  }}
                >
                  <SelectTrigger
                    aria-label="Select month"
                    size="sm"
                    className="w-28 min-w-0 px-1.5 text-xs"
                  >
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {monthNames.map((name, index) => (
                      <SelectItem key={name} value={String(index)}>
                        {name}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                <Select
                  value={String(month.getFullYear())}
                  items={years.map((year) => ({
                    value: String(year),
                    label: String(year),
                  }))}
                  onValueChange={(year) => {
                    if (typeof year === "string") {
                      setMonth(
                        (current) =>
                          new Date(Number(year), current.getMonth(), 1)
                      )
                    }
                  }}
                >
                  <SelectTrigger
                    aria-label="Select year"
                    size="sm"
                    className="w-20 min-w-0 px-1.5 text-xs"
                  >
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {years.map((year) => (
                      <SelectItem key={year} value={String(year)}>
                        {year}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                <Button
                  type="button"
                  variant="ghost"
                  size="icon-sm"
                  aria-label="Next month"
                  onClick={() =>
                    setMonth(
                      (current) =>
                        new Date(
                          current.getFullYear(),
                          current.getMonth() + 1,
                          1
                        )
                    )
                  }
                >
                  <ChevronRight />
                </Button>
              </div>
              <p className="mb-2 text-center text-xs text-muted-foreground">
                {helperText}
              </p>
              <div role="grid" aria-label="Choose date">
                <div role="row" className="mb-1 grid grid-cols-7">
                  {weekdays.map((day) => (
                    <span
                      key={day}
                      role="columnheader"
                      className="py-1 text-center text-xs text-muted-foreground"
                    >
                      {day}
                    </span>
                  ))}
                </div>
                <div className="grid grid-cols-7 gap-y-1">
                  {days.map((date) => {
                    const iso = dateToIso(date)
                    const isCurrentMonth = date.getMonth() === month.getMonth()
                    const isSelected = iso === value
                    const isToday = iso === dateToIso(new Date())
                    const isDisabled = disabled?.(date) ?? false
                    return (
                      <Button
                        key={iso}
                        type="button"
                        variant="ghost"
                        size="icon-sm"
                        role="gridcell"
                        aria-selected={isSelected}
                        aria-label={date.toLocaleDateString("en", {
                          dateStyle: "full",
                        })}
                        disabled={isDisabled}
                        onClick={() => selectDate(date)}
                        className={cn(
                          "mx-auto max-w-full text-sm hover:bg-accent hover:text-accent-foreground focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-30",
                          !isCurrentMonth && "text-muted-foreground/50",
                          isToday &&
                            !isSelected &&
                            "border border-primary-text",
                          isSelected &&
                            "bg-primary-button text-primary-button-foreground hover:bg-primary-button-hover hover:text-primary-button-foreground"
                        )}
                      >
                        {date.getDate()}
                      </Button>
                    )
                  })}
                </div>
              </div>
              {hasTimePicker && (
                <div className="mt-3 border-t pt-3">
                  <label
                    htmlFor={`${id ?? "calendar"}-time`}
                    className="mb-1.5 block text-xs font-medium"
                  >
                    {timeLabel}
                  </label>
                  <Input
                    id={`${id ?? "calendar"}-time`}
                    type="time"
                    required
                    aria-label={timeLabel}
                    value={timeValue ?? ""}
                    min={timeMin}
                    max={timeMax}
                    onChange={(event) => onTimeChange?.(event.target.value)}
                    className="bg-card"
                  />
                </div>
              )}
            </Popover.Popup>
          </Popover.Positioner>
        </Popover.Portal>
      </Popover.Root>
    </div>
  )
}
