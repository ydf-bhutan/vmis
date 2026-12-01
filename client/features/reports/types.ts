import type { PaginatedApiResponse } from "@/lib/api/types"

export type ReportKind =
  | "volunteers"
  | "events"
  | "schools"
  | "skills"
  | "clusters"
  | "dzongkhags"
  | "submissions"
  | "consolidated"
  | "mine"

export type ReportPageKind =
  Exclude<ReportKind, "mine"> | "my-reports" | "system"

export type ReportFilters = {
  period: "daily" | "weekly" | "monthly" | "yearly"
  date_from: string
  date_to: string
  organization_id: string
  dzongkhag_id: string
  event_type_id: string
  event_status: string
  gender?: string
  volunteer_status?: string
  organization_type_id?: string
  report_status?: string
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
  volunteer_growth_trends: { period: string; volunteers: number }[]
  top_volunteers: { name: string; events: number }[]
  trends: {
    period: string
    registrations: number
    participation: number
    events: number
  }[]
  events_by_category: { label: string; value: number }[]
  top_organizations: { label: string; value: number }[]
  school_attendance_rates: { label: string; value: number }[]
  top_dzongkhags: { label: string; value: number }[]
  reports_by_organization: { label: string; value: number }[]
  reports_by_dzongkhag: { label: string; value: number }[]
  submission_trends: ReportsOverview["trends"]
  participation_frequency: { label: string; value: number }[]
  participation_by_gender: { label: string; value: number }[]
  volunteers_by_gender: { label: string; value: number }[]
  gender_participation_trends: {
    period: string
    male: number
    female: number
  }[]
  event_participation_by_gender?: {
    label: string
    male: number
    female: number
  }[]
  verified_achievements: { label: string; value: number }[]
  verified_achievement_trends: {
    period: string
    skills: number
    achievements: number
  }[]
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
    organization_types?: { id: string; label: string }[]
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

export type ConsolidatedReport = {
  id: string
  dzongkhag_id: string
  dzongkhag_name: string
  title: string
  date_from: string
  date_to: string
  activities: string
  achievements: string
  challenges: string
  recommendations: string
  remarks: string
  status: string
  review_comment?: string | null
  submitted_at?: string | null
  stats: {
    relevant_events: number
    reporting_schools: number
    unique_participants: number
    verified_attendance: number
    source_reports: number
  }
  sources: {
    report_id: string
    event_id: string
    event_title: string
    organization: string
    event_date: string
    verified_participants: number
    status: string
  }[]
}

export type ConsolidatedPreview = Omit<ConsolidatedReport, "id"> & {
  existing_id?: string | null
  status?: string | null
}

export type ConsolidatedReportInput = Pick<
  ConsolidatedReport,
  | "dzongkhag_id"
  | "title"
  | "date_from"
  | "date_to"
  | "activities"
  | "achievements"
  | "challenges"
  | "recommendations"
  | "remarks"
> & { workflow_action: "SAVE_DRAFT" | "SUBMIT" }

export type SystemReportInput = {
  title: string
  period: ReportFilters["period"]
  date_from: string
  date_to: string
  conclusions: string
}

export type SystemReportListItem = {
  id: string
  title: string
  period: string
  date_from: string
  date_to: string
  conclusions: string
  generated_at: string
  updated_at: string
}

export type SystemReport = SystemReportListItem & {
  snapshot: ReportsOverview
}
