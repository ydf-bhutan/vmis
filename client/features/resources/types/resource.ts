export type ResourceStatus = "DRAFT" | "ACTIVE" | "ARCHIVED"

export type ResourceReference = {
  id: string
  code?: string | null
  name: string
}

export type ResourceAttachment = {
  id: string
  file_id: string
  file_name: string
  file_size: number
  mime_type: string
  created_at: string
}

export type ResourceSummary = {
  id: string
  name: string
  category: ResourceReference
  resource_date: string
  status: ResourceStatus
  is_public: boolean
  access_label: string
  attachment_count: number
  youtube_video_id: string | null
  learning_platform_url?: string | null
  created_at: string
  updated_at: string
}

export type ManagedResource = ResourceSummary & {
  description: string
  youtube_video_id: string | null
  access_all: boolean
  roles: ResourceReference[]
  attachments: ResourceAttachment[]
  archived_at: string | null
}

export type ResourceOptions = {
  categories: ResourceReference[]
  roles: ResourceReference[]
  attachment: {
    purpose: string
    max_size_bytes: number
    mime_types: string[]
  }
}

export type ResourceFilters = {
  page: number
  search: string
  status: ResourceStatus | "ALL"
  category_id: string
  material_type?: "ALL" | "DOCUMENTS" | "VIDEOS" | "ANY"
  sort_by: "name" | "resource_date" | "created_at"
  sort_order: "asc" | "desc"
}

export type ResourceInput = {
  name: string
  resource_category_id: string
  resource_date: string
  description: string
  youtube_url: string | null
  learning_platform_url?: string | null
  access_all: boolean
  role_ids: string[]
  is_public: boolean
}

export type PublicResourceSummary = Pick<
  ResourceSummary,
  | "id"
  | "name"
  | "category"
  | "resource_date"
  | "attachment_count"
  | "youtube_video_id"
  | "learning_platform_url"
>

export type PublicResource = PublicResourceSummary & {
  description: string
  attachments: Omit<ResourceAttachment, "file_id" | "created_at">[]
}

export type ResourceCreateInput = ResourceInput & {
  action: "DRAFT" | "ACTIVE"
  attachment_file_ids: string[]
}

export type ResourceUpdateInput = ResourceInput & {
  status?: "DRAFT" | "ACTIVE"
  attachment_file_ids?: string[]
}
