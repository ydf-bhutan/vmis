export type ApiResourceCategory = {
  id: string
  name: string
  description: string | null
  is_active: boolean
  created_at?: string
  updated_at?: string
}

export type ResourceCategoryInput = {
  name: string
  description: string | null
}

export type ResourceCategoryStatus = "ACTIVE" | "INACTIVE"
