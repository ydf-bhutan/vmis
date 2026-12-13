export type Recipient = "VOLUNTEER" | "COORDINATOR" | "BOTH"
export type Measurement =
  | "VERIFIED_VOLUNTEER_HOURS"
  | "COORDINATOR_SERVICE_YEARS"
  | "VERIFIED_ACHIEVEMENT"
export type AwardMethod = "AUTOMATIC" | "MANUAL"
export type BadgeRule = {
  id: string
  recognition_level_id: string
  code: string
  name: string
  description: string | null
  badge_file_id: string | null
  display_order: number
  eligible_user_type: Recipient
  measurement_type: Measurement
  threshold_value: string | null
  award_method: AwardMethod
  award_certificate_when_earned?: boolean
  effective_at: string
  expires_at: string | null
  is_active: boolean
  created_at: string
  updated_at: string
}
export type BadgeRuleInput = Omit<
  BadgeRule,
  | "id"
  | "recognition_level_id"
  | "code"
  | "created_at"
  | "updated_at"
  | "is_active"
> & { is_active?: boolean }
export type BadgeOptions = {
  eligible_user_types: { value: Recipient; label: string }[]
  measurement_types: {
    value: Measurement
    label: string
    unit: string | null
  }[]
  award_methods: { value: AwardMethod; label: string }[]
  artwork: { purpose: string; max_size_bytes: number; mime_types: string[] }
}
export type BadgeFilters = {
  sort_order?: "asc" | "desc"
  page: number
  search: string
  status: "all" | "active" | "inactive"
  recipient: Recipient | "all"
  measurement: Measurement | "all"
  method: AwardMethod | "all"
}
export const badgeLabels = {
  VOLUNTEER: "Volunteer",
  COORDINATOR: "Coordinator",
  BOTH: "Volunteer and coordinator",
  VERIFIED_VOLUNTEER_HOURS: "Verified Volunteer Hours",
  COORDINATOR_SERVICE_YEARS: "Coordinator Service",
  VERIFIED_ACHIEVEMENT: "Verified Achievement",
  AUTOMATIC: "Automatic",
  MANUAL: "Manual",
}
export function thresholdLabel(rule: BadgeRule) {
  if (rule.threshold_value === null) return "—"
  const amount = Number(rule.threshold_value)
  const unit =
    rule.measurement_type === "COORDINATOR_SERVICE_YEARS"
      ? amount === 1
        ? "year of service"
        : "years of service"
      : amount === 1
        ? "verified hour"
        : "verified hours"
  return `${amount.toLocaleString()} ${unit}`
}
