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
  access_label: string
  attachment_count: number
  created_at: string
  updated_at: string
}

export type ManagedResource = ResourceSummary & {
  description: string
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
  sort_by: "name" | "resource_date" | "created_at"
  sort_order: "asc" | "desc"
}

export type ResourceInput = {
  name: string
  resource_category_id: string
  resource_date: string
  description: string
  access_all: boolean
  role_ids: string[]
}

export type ResourceCreateInput = ResourceInput & {
  action: "DRAFT" | "ACTIVE"
  attachment_file_ids: string[]
}

export type ResourceUpdateInput = ResourceInput & {
  status?: "DRAFT" | "ACTIVE"
  attachment_file_ids?: string[]
}
