"use client"

import { useId } from "react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import type { ReportFilters, ReportsOverview } from "../types"

const periods = ["daily", "weekly", "monthly", "yearly"] as const
function iso(date: Date) {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`
}
function weekValue(value: string) {
  const date = new Date(`${value}T00:00:00`)
  const target = new Date(date)
  target.setDate(target.getDate() + 4 - (target.getDay() || 7))
  const start = new Date(target.getFullYear(), 0, 1)
  return `${target.getFullYear()}-W${String(Math.ceil(((+target - +start) / 86400000 + 1) / 7)).padStart(2, "0")}`
}
function range(period: ReportFilters["period"], value: string) {
  if (period === "daily") return { date_from: value, date_to: value }
  if (period === "weekly") {
    const [year, week] = value.split("-W").map(Number)
    const fourth = new Date(year, 0, 4)
    const monday = new Date(fourth)
    monday.setDate(
      fourth.getDate() - (fourth.getDay() || 7) + 1 + (week - 1) * 7
    )
    const sunday = new Date(monday)
    sunday.setDate(monday.getDate() + 6)
    return { date_from: iso(monday), date_to: iso(sunday) }
  }
  const year = Number(value.slice(0, 4))
  if (period === "yearly")
    return { date_from: `${year}-01-01`, date_to: `${year}-12-31` }
  const month = Number(value.slice(5, 7))
  return { date_from: `${value}-01`, date_to: iso(new Date(year, month, 0)) }
}
export function defaultReportFilters(): ReportFilters {
  const today = new Date()
  const month = iso(today).slice(0, 7)
  return {
    period: "monthly",
    ...range("monthly", month),
    organization_id: "",
    dzongkhag_id: "",
    event_type_id: "",
    event_status: "",
  }
}

export function ReportFiltersBar({
  filters,
  options,
  onChange,
  showContextFilters = true,
}: {
  filters: ReportFilters
  options?: ReportsOverview["options"]
  onChange: (next: ReportFilters) => void
  showContextFilters?: boolean
}) {
  const currentYear = new Date().getFullYear()
  const selected =
    filters.period === "daily"
      ? filters.date_from
      : filters.period === "weekly"
        ? weekValue(filters.date_from)
        : filters.period === "monthly"
          ? filters.date_from.slice(0, 7)
          : filters.date_from.slice(0, 4)
  const set = (key: keyof ReportFilters, value: string) =>
    onChange({ ...filters, [key]: value })
  const choosePeriod = (period: ReportFilters["period"]) => {
    const now = iso(new Date())
    const value =
      period === "daily"
        ? now
        : period === "weekly"
          ? weekValue(now)
          : period === "monthly"
            ? now.slice(0, 7)
            : String(currentYear)
    onChange({ ...filters, period, ...range(period, value) })
  }
  return (
    <section
      aria-label="Report filters"
      className="space-y-4 rounded-xl border bg-card p-4 sm:p-5"
    >
      <div
        className="flex flex-wrap items-center gap-2"
        role="group"
        aria-label="Reporting period"
      >
        {periods.map((period) => (
          <Button
            key={period}
            size="sm"
            variant={filters.period === period ? "default" : "outline"}
            aria-pressed={filters.period === period}
            onClick={() => choosePeriod(period)}
          >
            {period[0].toUpperCase() + period.slice(1)}
          </Button>
        ))}
      </div>
      <div
        className={`grid gap-4 sm:grid-cols-2 ${showContextFilters ? "lg:grid-cols-3 xl:grid-cols-5" : "lg:max-w-sm"}`}
      >
        <div className="grid gap-2">
          <Label htmlFor="report-period-value">
            {filters.period === "daily"
              ? "Date"
              : filters.period === "weekly"
                ? "Week"
                : filters.period === "monthly"
                  ? "Month"
                  : "Year"}
          </Label>
          {filters.period === "yearly" ? (
            <Select
              value={selected}
              onValueChange={(value) =>
                onChange({
                  ...filters,
                  ...range("yearly", value ?? String(currentYear)),
                })
              }
            >
              <SelectTrigger id="report-period-value" className="w-full">
                <SelectValue>{selected}</SelectValue>
              </SelectTrigger>
              <SelectContent>
                {Array.from(
                  { length: 12 },
                  (_, index) => currentYear + 1 - index
                ).map((year) => (
                  <SelectItem key={year} value={String(year)}>
                    {year}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          ) : (
            <Input
              id="report-period-value"
              type={
                filters.period === "weekly"
                  ? "week"
                  : filters.period === "monthly"
                    ? "month"
                    : "date"
              }
              max={`${currentYear + 2}${filters.period === "weekly" ? "-W53" : filters.period === "monthly" ? "-12" : "-12-31"}`}
              value={selected}
              onChange={(event) =>
                event.target.value &&
                onChange({
                  ...filters,
                  ...range(filters.period, event.target.value),
                })
              }
            />
          )}
        </div>
        {showContextFilters && (
          <>
            <FilterSelect
              label="Dzongkhag"
              value={filters.dzongkhag_id}
              allLabel="All Dzongkhags"
              items={options?.dzongkhags}
              onValue={(value) => set("dzongkhag_id", value)}
            />
            <FilterSelect
              label="Organization / Institution"
              value={filters.organization_id}
              allLabel="All Organizations / Institutions"
              items={options?.organizations}
              onValue={(value) => set("organization_id", value)}
            />
            <FilterSelect
              label="Event category"
              value={filters.event_type_id}
              allLabel="All categories"
              items={options?.event_types}
              onValue={(value) => set("event_type_id", value)}
            />
            <FilterSelect
              label="Event status"
              value={filters.event_status}
              allLabel="All statuses"
              items={[
                "DRAFT",
                "PENDING_APPROVAL",
                "OPEN",
                "REJECTED",
                "COMPLETED",
                "CANCELLED",
                "ARCHIVED",
              ].map((id) => ({
                id,
                label: id.replaceAll("_", " ").toLowerCase(),
              }))}
              onValue={(value) => set("event_status", value)}
            />
          </>
        )}
      </div>
      <div className="flex justify-end">
        <Button
          size="sm"
          variant="outline"
          onClick={() => onChange(defaultReportFilters())}
        >
          Clear filters
        </Button>
      </div>
    </section>
  )
}

function FilterSelect({
  label,
  value,
  allLabel,
  items,
  onValue,
}: {
  label: string
  value: string
  allLabel: string
  items?: { id: string; label: string }[]
  onValue: (value: string) => void
}) {
  const id = useId()
  const selectedLabel = value
    ? (items?.find((item) => item.id === value)?.label ?? "Select an option")
    : allLabel
  return (
    <div className="grid min-w-0 gap-2">
      <Label htmlFor={id}>{label}</Label>
      <Select
        value={value || "all"}
        onValueChange={(next) => onValue(next === "all" ? "" : (next ?? ""))}
      >
        <SelectTrigger id={id} className="w-full min-w-0">
          <SelectValue>{selectedLabel}</SelectValue>
        </SelectTrigger>
        <SelectContent>
          <SelectItem value="all">{allLabel}</SelectItem>
          {items?.map((item) => (
            <SelectItem key={item.id} value={item.id}>
              {item.label}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </div>
  )
}
