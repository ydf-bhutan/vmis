import type { PaginatedApiResponse } from "@/lib/api/types"

export type ReportKind =
  | "volunteers"
  | "events"
  | "clusters"
  | "dzongkhags"
  | "submissions"
  | "consolidated"
  | "mine"

export type ReportPageKind = Exclude<ReportKind, "mine"> | "my-reports"

export type ReportFilters = {
  period: "daily" | "weekly" | "monthly" | "yearly"
  date_from: string
  date_to: string
  organization_id: string
  dzongkhag_id: string
  event_type_id: string
  event_status: string
}

export type ReportMetric = {
  key: string
  label: string
  value: number
  unit: "count" | "hours" | "percent"
  detail_href?: string | null
}

export type ReportsOverview = {
  filters: ReportFilters
  metrics: ReportMetric[]
  trends: {
    period: string
    registrations: number
    participation: number
    events: number
  }[]
  volunteer_distribution: { label: string; value: number }[]
  events_by_category: { label: string; value: number }[]
  top_organizations: { label: string; value: number }[]
  top_dzongkhags: { label: string; value: number }[]
  event_statuses: { label: string; value: number }[]
  report_statuses: { label: string; value: number }[]
  reports_by_organization: { label: string; value: number }[]
  report_status_by_organization: {
    label: string
    draft: number
    submitted: number
    returned: number
    approved: number
  }[]
  reports_by_dzongkhag: { label: string; value: number }[]
  submission_trends: ReportsOverview["trends"]
  participation_frequency: { label: string; value: number }[]
  recent_completed_events: {
    id: string
    title: string
    completed_at: string | null
    registrations: number
    attendance: number
  }[]
  attention: { key: string; label: string; count: number; href: string }[]
  options: {
    organizations: { id: string; label: string }[]
    dzongkhags: { id: string; label: string }[]
    event_types: { id: string; label: string }[]
  }
}

export type ReportRow = {
  id: string
  report_id?: string | null
  primary: string
  secondary?: string | null
  status?: string | null
  values: Record<string, number | string | null>
  actions: ("FORWARD" | "RETURN" | "APPROVE" | "RESUBMIT")[]
}

export type ReportRows = PaginatedApiResponse<ReportRow>
