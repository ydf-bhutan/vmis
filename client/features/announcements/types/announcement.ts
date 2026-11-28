export type AnnouncementStatus =
  "DRAFT" | "SCHEDULED" | "PUBLISHED" | "ARCHIVED"

export type AudienceReference = {
  id: string
  code?: string | null
  name: string
}
export type AnnouncementAttachment = {
  id: string
  file_id: string
  file_name: string
  file_size: number
  mime_type: string
  created_at: string
}
export type AnnouncementSummary = {
  id: string
  title: string
  status: AnnouncementStatus
  audience_label: string | null
  publish_at: string | null
  created_at: string
  updated_at: string
  edited_at: string | null
  excerpt: string
  attachment_count: number
}
export type Announcement = AnnouncementSummary & {
  content: string
  publish_method: "NOW" | "SCHEDULED" | null
  target_all: boolean | null
  roles: AudienceReference[]
  locations: AudienceReference[]
  organizations: AudienceReference[]
  attachments: AnnouncementAttachment[]
  scheduled_at: string | null
  published_at: string | null
  archived_at: string | null
}
export type AudienceOptions = {
  roles: AudienceReference[]
  locations: AudienceReference[]
  organizations: AudienceReference[]
  attachment: {
    purpose: string
    max_size_bytes: number
    mime_types: string[]
  }
}
export type AnnouncementFilters = {
  page: number
  search: string
  status: AnnouncementStatus | "ALL"
  audience: "ALL" | "TARGETED" | "ANY"
  sort_order: "asc" | "desc"
}
export type AudienceInput = {
  target_all: boolean
  role_ids: string[]
  location_ids: string[]
  organization_ids: string[]
}
export type AnnouncementCreateInput = AudienceInput & {
  title: string
  content: string
  action: "DRAFT" | "PUBLISH_NOW" | "SCHEDULE"
  scheduled_at: string | null
  attachment_file_ids: string[]
}
export type AnnouncementUpdateInput = AudienceInput & {
  title: string
  content: string
  expected_updated_at?: string
}
