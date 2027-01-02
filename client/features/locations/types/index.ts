import type { PaginationParams } from "@/lib/api/types"

export const locationCategories = [
  "ADMINISTRATIVE",
  "ELECTORAL",
  "URBAN",
  "LOCALITY",
  "OTHER",
] as const
export type LocationCategory = (typeof locationCategories)[number]
export type LocationType = {
  id: string
  code: string
  name: string
  category: LocationCategory
  level_order: number
  is_required: boolean
  is_active: boolean
  sort_order: number
  created_at: string
  updated_at: string
}
export type ParentRule = {
  parent_type_id: string
  child_type_id: string
  created_at: string
}
export type LocationHierarchy = {
  types: LocationType[]
  parent_rules: ParentRule[]
}
export type LocationSummary = {
  id: string
  location_type_id: string
  parent_id: string | null
  name: string
  is_active: boolean
}
export type Location = LocationSummary & {
  local_name: string | null
  latitude: string | null
  longitude: string | null
  sort_order: number
  created_at: string
  updated_at: string
}
export type LocationPath = { locations: LocationSummary[] }
export type LocationTreeNode = LocationSummary & {
  children: LocationTreeNode[]
}
export type LocationTypeInput = Pick<
  LocationType,
  "name" | "code" | "category" | "level_order" | "is_required" | "sort_order"
> & { is_active?: boolean }
export type LocationTypeUpdate = Omit<LocationTypeInput, "is_active">
export type LocationInput = Pick<
  LocationSummary,
  "location_type_id" | "parent_id" | "name"
> & {
  local_name: string | null
  latitude: number | null
  longitude: number | null
  sort_order: number
  is_active?: boolean
}
export type LocationUpdate = Omit<
  LocationInput,
  "location_type_id" | "parent_id" | "is_active"
>
export type TypeFilters = PaginationParams & {
  sort?: "name" | "-name"
  search?: string
  category?: LocationCategory
  level_order?: number
  is_active?: boolean
  include_inactive?: boolean
}
export type LocationFilters = PaginationParams & {
  location_type_id?: string
  type_code?: string
  parent_id?: string
  search?: string
  root_only?: boolean
  is_active?: boolean
  include_inactive?: boolean
  sort?:
    | "name"
    | "-name"
    | "sort_order"
    | "-sort_order"
    | "created_at"
    | "-created_at"
}
export type PublicChildrenFilters = PaginationParams & {
  location_type_code?: string
  search?: string
}
export type LocationSearchFilters = {
  q: string
  location_type_code?: string
  parent_id?: string
  limit?: number
}
export type TreeFilters = {
  root_id?: string
  max_depth?: number
  include_inactive?: boolean
}
export type StatusFilter = "active" | "inactive" | "all"
