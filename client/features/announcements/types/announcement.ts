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
  /** Pinned, and its end time (if any) has not passed. */
  is_pinned: boolean
  /**
   * Published to this reader since they joined (at most 30 days back) and not
   * opened yet.
   */
  is_unread: boolean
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
  /** When the pin ends; null while pinned means until someone unpins it. */
  pinned_until: string | null
  read_at: string | null
  /** Readers who opened it; managers only, once published. */
  read_count: number | null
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
  unread_only?: boolean
}
export type AudienceInput = {
  target_all: boolean
  role_ids: string[]
  location_ids: string[]
  organization_ids: string[]
}
export type PinInput = {
  is_pinned: boolean
  pinned_until: string | null
}
export type AnnouncementCreateInput = AudienceInput &
  PinInput & {
    title: string
    content: string
    action: "DRAFT" | "PUBLISH_NOW" | "SCHEDULE"
    scheduled_at: string | null
    attachment_file_ids: string[]
  }
export type AnnouncementUpdateInput = AudienceInput &
  PinInput & {
    title: string
    content: string
    /** Newly uploaded files to attach. */
    attachment_file_ids: string[]
    /** Existing attachments to remove. */
    remove_attachment_ids: string[]
    expected_updated_at?: string
  }
export type AnnouncementFeed = {
  unread_count: number
  latest_unread: AnnouncementSummary | null
  /** Live pins, newest first. */
  pinned: AnnouncementSummary[]
  /** Newest unpinned announcements. */
  recent: AnnouncementSummary[]
}
export type AnnouncementReader = {
  user_id: string
  name: string
  read_at: string
}
