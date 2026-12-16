"use client"

import { useId } from "react"
import { X } from "lucide-react"
import { ListToolbar } from "@/components/list-toolbar"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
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
    gender: "",
    volunteer_status: "",
    organization_type_id: "",
    report_status: "",
  }
}

export function ReportFiltersBar({
  filters,
  options,
  onChange,
  showContextFilters = true,
  scopeOnly = false,
  showEventType = !scopeOnly,
  fixedPeriod = false,
  resetScope,
  showDzongkhag = true,
  showOrganization = true,
  showOrganizationType = false,
  showReportStatus = false,
  showVolunteerStatus = true,
  onRefresh,
  refreshing,
}: {
  filters: ReportFilters
  options?: ReportsOverview["options"]
  onChange: (next: ReportFilters) => void
  showContextFilters?: boolean
  scopeOnly?: boolean
  showEventType?: boolean
  fixedPeriod?: boolean
  resetScope?: Pick<ReportFilters, "organization_id" | "dzongkhag_id">
  showDzongkhag?: boolean
  showOrganization?: boolean
  showOrganizationType?: boolean
  showReportStatus?: boolean
  showVolunteerStatus?: boolean
  onRefresh?: () => void
  refreshing?: boolean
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
  const appliedFilters = activeFilters(filters, options, showVolunteerStatus)
  return (
    <ListToolbar
      onRefresh={onRefresh}
      refreshing={refreshing}
      refreshLabel="Refresh report"
      role="region"
      aria-label="Report filters"
      activeCount={appliedFilters.length}
    >
      <div className="w-full min-w-0 space-y-4 @min-3xl/list-toolbar:rounded-xl @min-3xl/list-toolbar:border @min-3xl/list-toolbar:bg-card @min-3xl/list-toolbar:p-5">
        <div className="grid gap-4 @min-md/list-toolbar:grid-cols-2 @min-3xl/list-toolbar:grid-cols-3 @min-5xl/list-toolbar:grid-cols-5">
          {!fixedPeriod && (
            <div className="grid gap-2">
              <Label htmlFor="report-period">Period</Label>
              <Select
                value={filters.period}
                onValueChange={(value) =>
                  choosePeriod((value ?? "monthly") as ReportFilters["period"])
                }
              >
                <SelectTrigger id="report-period" className="w-full">
                  <SelectValue>
                    {filters.period[0].toUpperCase() + filters.period.slice(1)}
                  </SelectValue>
                </SelectTrigger>
                <SelectContent>
                  {periods.map((period) => (
                    <SelectItem key={period} value={period}>
                      {period[0].toUpperCase() + period.slice(1)}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          )}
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
              {showDzongkhag && (
                <FilterSelect
                  label="Dzongkhag"
                  value={filters.dzongkhag_id}
                  allLabel="All Dzongkhags"
                  items={options?.dzongkhags}
                  onValue={(value) => set("dzongkhag_id", value)}
                />
              )}
              {showOrganization && (
                <FilterSelect
                  label="Organization / Institution"
                  value={filters.organization_id}
                  allLabel="All Organizations / Institutions"
                  items={options?.organizations}
                  onValue={(value) => set("organization_id", value)}
                />
              )}
              {showOrganizationType && (
                <FilterSelect
                  label="Organization type"
                  value={filters.organization_type_id ?? ""}
                  allLabel="All types"
                  items={options?.organization_types}
                  onValue={(value) => set("organization_type_id", value)}
                />
              )}
              {showEventType && (
                <FilterSelect
                  label="Event type"
                  value={filters.event_type_id}
                  allLabel="All event types"
                  items={options?.event_types}
                  onValue={(value) => set("event_type_id", value)}
                />
              )}
              {!scopeOnly && (
                <>
                  <FilterSelect
                    label="Volunteer gender"
                    value={filters.gender ?? ""}
                    allLabel="All genders"
                    items={[
                      { id: "MALE", label: "Male" },
                      { id: "FEMALE", label: "Female" },
                      { id: "OTHER", label: "Other" },
                      { id: "PREFER_NOT_TO_SAY", label: "Prefer not to say" },
                    ]}
                    onValue={(value) => set("gender", value)}
                  />
                </>
              )}
              {showVolunteerStatus && (
                <FilterSelect
                  label="Volunteer status"
                  value={filters.volunteer_status ?? ""}
                  allLabel="All statuses"
                  items={["PENDING", "ACTIVE", "SUSPENDED", "DEACTIVATED"].map(
                    (id) => ({
                      id,
                      label: id[0] + id.slice(1).toLowerCase(),
                    })
                  )}
                  onValue={(value) => set("volunteer_status", value)}
                />
              )}
              {showReportStatus && (
                <FilterSelect
                  label="Report status"
                  value={filters.report_status ?? ""}
                  allLabel="All report statuses"
                  items={["DRAFT", "SUBMITTED", "RETURNED", "APPROVED"].map(
                    (id) => ({ id, label: id[0] + id.slice(1).toLowerCase() })
                  )}
                  onValue={(value) => set("report_status", value)}
                />
              )}
            </>
          )}
        </div>
        {appliedFilters.length > 0 && (
          <div className="flex flex-wrap items-center gap-2 border-t pt-3">
            <span className="text-xs font-medium text-muted-foreground">
              Active filters
            </span>
            {appliedFilters.map(({ key, label }) => (
              <Badge key={key} variant="outline" className="h-7 gap-1.5 pr-1">
                {label}
                <Button
                  type="button"
                  size="icon-xs"
                  variant="ghost"
                  aria-label={`Remove ${label} filter`}
                  onClick={() => set(key, "")}
                >
                  <X />
                </Button>
              </Badge>
            ))}
          </div>
        )}
        <div className="flex justify-end border-t pt-3">
          <Button
            size="sm"
            variant="outline"
            onClick={() =>
              onChange({
                ...(fixedPeriod ? filters : defaultReportFilters()),
                organization_id: resetScope?.organization_id ?? "",
                dzongkhag_id: resetScope?.dzongkhag_id ?? "",
              })
            }
          >
            Clear filters
          </Button>
        </div>
      </div>
    </ListToolbar>
  )
}

function activeFilters(
  filters: ReportFilters,
  options?: ReportsOverview["options"],
  showVolunteerStatus = true
): { key: keyof ReportFilters; label: string }[] {
  const selected = (
    key: keyof ReportFilters,
    value: string | undefined,
    label: string,
    items?: { id: string; label: string }[]
  ) =>
    value
      ? [
          {
            key,
            label: `${label}: ${items?.find((item) => item.id === value)?.label ?? value}`,
          },
        ]
      : []
  return [
    ...selected(
      "dzongkhag_id",
      filters.dzongkhag_id,
      "Dzongkhag",
      options?.dzongkhags
    ),
    ...selected(
      "organization_id",
      filters.organization_id,
      "Organization / Institution",
      options?.organizations
    ),
    ...selected(
      "organization_type_id",
      filters.organization_type_id,
      "Organization type",
      options?.organization_types
    ),
    ...selected(
      "event_type_id",
      filters.event_type_id,
      "Event type",
      options?.event_types
    ),
    ...selected("gender", filters.gender, "Gender", [
      { id: "MALE", label: "Male" },
      { id: "FEMALE", label: "Female" },
      { id: "OTHER", label: "Other" },
      { id: "PREFER_NOT_TO_SAY", label: "Prefer not to say" },
    ]),
    ...(showVolunteerStatus
      ? selected(
          "volunteer_status",
          filters.volunteer_status,
          "Volunteer status"
        )
      : []),
    ...selected("report_status", filters.report_status, "Report status"),
  ]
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
