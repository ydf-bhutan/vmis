"use client"

import type { ReactNode } from "react"
import { X } from "lucide-react"
import { ListToolbar } from "@/components/list-toolbar"
import { ToolbarFilter } from "@/components/toolbar-filter"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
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
  actions,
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
  /** Page commands shown beside refresh, such as asking Vimo. */
  actions?: ReactNode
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
  const periodName =
    filters.period === "daily"
      ? "Date"
      : filters.period === "weekly"
        ? "Week"
        : filters.period === "monthly"
          ? "Month"
          : "Year"
  const clear = () =>
    onChange({
      ...(fixedPeriod ? filters : defaultReportFilters()),
      organization_id: resetScope?.organization_id ?? "",
      dzongkhag_id: resetScope?.dzongkhag_id ?? "",
    })
  const choice = (
    key: keyof ReportFilters,
    label: string,
    allLabel: string,
    items?: { id: string; label: string }[]
  ) => (
    <ToolbarFilter
      key={key}
      label={label}
      value={String(filters[key] ?? "")}
      onChange={(value) => set(key, value)}
      options={[
        { value: "", label: allLabel },
        ...(items ?? []).map((item) => ({ value: item.id, label: item.label })),
      ]}
    />
  )
  return (
    <ListToolbar
      onRefresh={onRefresh}
      refreshing={refreshing}
      refreshLabel="Refresh report"
      role="region"
      aria-label="Report filters"
      activeCount={appliedFilters.length}
      actions={actions}
      // The reporting period is the main choice; the rest narrow it down.
      primaryControl={
        <div data-paired="" className="flex min-w-0 gap-2">
          {!fixedPeriod && (
            <Select
              value={filters.period}
              onValueChange={(value) =>
                choosePeriod((value ?? "monthly") as ReportFilters["period"])
              }
            >
              <SelectTrigger
                aria-label="Reporting period"
                className="w-28 shrink-0 bg-card"
              >
                <SelectValue>{capitalize(filters.period)}</SelectValue>
              </SelectTrigger>
              <SelectContent>
                {periods.map((period) => (
                  <SelectItem key={period} value={period}>
                    {capitalize(period)}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          )}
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
              <SelectTrigger
                aria-label={periodName}
                className="min-w-0 flex-1 bg-card"
              >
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
              aria-label={periodName}
              className="min-w-0 flex-1 bg-card"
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
      }
      secondaryActions={
        appliedFilters.length > 0 && (
          <Button variant="ghost" onClick={clear}>
            <X aria-hidden="true" /> Clear filters
          </Button>
        )
      }
    >
      {showContextFilters && (
        <>
          {showDzongkhag &&
            choice(
              "dzongkhag_id",
              "Dzongkhag",
              "All Dzongkhags",
              options?.dzongkhags
            )}
          {showOrganization &&
            choice(
              "organization_id",
              "Organization / Institution",
              "All Organizations / Institutions",
              options?.organizations
            )}
          {showOrganizationType &&
            choice(
              "organization_type_id",
              "Organization type",
              "All types",
              options?.organization_types
            )}
          {showEventType &&
            choice(
              "event_type_id",
              "Event type",
              "All event types",
              options?.event_types
            )}
          {!scopeOnly &&
            choice("gender", "Volunteer gender", "All genders", genders)}
          {showVolunteerStatus &&
            choice(
              "volunteer_status",
              "Volunteer status",
              "All statuses",
              ["PENDING", "ACTIVE", "SUSPENDED", "DEACTIVATED"].map((id) => ({
                id,
                label: capitalize(id.toLowerCase()),
              }))
            )}
          {showReportStatus &&
            choice(
              "report_status",
              "Report status",
              "All report statuses",
              ["DRAFT", "SUBMITTED", "RETURNED", "APPROVED"].map((id) => ({
                id,
                label: capitalize(id.toLowerCase()),
              }))
            )}
        </>
      )}
    </ListToolbar>
  )
}

const genders = [
  { id: "MALE", label: "Male" },
  { id: "FEMALE", label: "Female" },
  { id: "OTHER", label: "Other" },
  { id: "PREFER_NOT_TO_SAY", label: "Prefer not to say" },
]

function capitalize(value: string) {
  return value[0].toUpperCase() + value.slice(1)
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
    ...selected("gender", filters.gender, "Gender", genders),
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
