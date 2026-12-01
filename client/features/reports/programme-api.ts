import { authenticatedApiRequest as request } from "@/lib/api/authenticated-request"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import type { ReportFilters, ReportsOverview } from "./types"

export const programmeApi = "/api/v1/programme-reports"
export const reportKinds = {
  YVIA_PROGRESS: "Y-VIA progress report",
  UPSHIFT_PROGRESS: "UPSHIFT progress report",
  UPSHIFT_CHECK_IN: "UPSHIFT monthly check-in",
  ANNUAL_WORK_PLAN: "Annual Work Plan",
  DISTRICT_SUMMARY: "Dzongkhag summary",
} as const

export type ProgrammeKind = keyof typeof reportKinds
export type ProgrammeView = "mine" | "district" | "admin"
export type RoutingMode = "VIA_DZONGKHAG" | "DIRECT_TO_ADMIN"
export type Routing = { mode: RoutingMode; version: number }
export type ProgrammeReport = {
  id: string
  title: string
  kind: ProgrammeKind
  date_from: string
  date_to: string
  dzongkhag_id: string | null
  scope_name: string
  created_at: string
  status: "WITH_DZONGKHAG" | "WITH_ADMIN"
  forwarded_in_id: string | null
}
export type ScopeOptions = {
  organizations: { id: string; name: string }[]
  dzongkhags: { id: string; name: string }[]
  routing: RoutingMode
}

export function programmeReports(
  view: ProgrammeView,
  page: number,
  signal?: AbortSignal,
  search = "",
  kind = ""
) {
  const params = new URLSearchParams({ view, page: String(page) })
  if (search.trim()) params.set("search", search.trim())
  if (kind) params.set("kind", kind)
  return request<PaginatedApiResponse<ProgrammeReport>>(
    `${programmeApi}?${params}`,
    { signal }
  )
}

export async function programmeData<T>(path: string, init?: RequestInit) {
  return (await request<ApiResponse<T>>(`${programmeApi}${path}`, init)).data
}

export type Turnout = { present: number; absent: number }
export type EventOrder = "recent" | "demand" | "review"
export type ProgrammeEvent = Turnout & {
  id: string
  title: string
  day: string
  status: string
  capacity: number | null
  confirmed: number
  waitlisted: number
  pending_review: number
  event_href: string | null
  attendance_href: string | null
  feedback_responses: number | null
  rating: number | null
  rating_responses: number
  feedback_excerpt: string | null
}
export type ProgrammeAnalytics = Turnout & {
  role: string
  options: ReportsOverview["options"]
  total_events: number
  completed_events: number
  unique_volunteers: number
  verified_hours: number
  pending_review: number
  active_volunteers: number | null
  new_volunteers: number | null
  trend: { month: string; events: number; attendance: number }[]
  comparison: (Turnout & { id: string; label: string; events: number })[]
  events: ProgrammeEvent[]
  submissions: { label: string; count: number; href: string } | null
}

export function programmeAnalytics(
  filters: ReportFilters,
  page: number,
  signal?: AbortSignal,
  order: EventOrder = "recent"
) {
  const query = new URLSearchParams({
    date_from: filters.date_from,
    date_to: filters.date_to,
    page: String(page),
    event_order: order,
  })
  for (const key of [
    "organization_id",
    "dzongkhag_id",
    "event_type_id",
  ] as const) {
    if (filters[key]) query.set(key, filters[key])
  }
  return programmeData<ProgrammeAnalytics>(`/analytics?${query}`, { signal })
}

export function turnoutRate({ present, absent }: Turnout) {
  const resolved = present + absent
  return resolved ? `${((100 * present) / resolved).toFixed(1)}%` : "—"
}
