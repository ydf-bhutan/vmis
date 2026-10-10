import type { PaginationParams } from "@/lib/api/types"

export type Country = {
  id: string
  name: string
  official_name: string | null
  iso2: string
  iso3: string
  numeric_code: string | null
  structured_locations_enabled: boolean
  is_active: boolean
  created_at: string
  updated_at: string
}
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
  country_id: string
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
export type CountryHierarchy = {
  country: Country
  types: LocationType[]
  parent_rules: ParentRule[]
}
export type LocationSummary = {
  id: string
  country_id: string
  location_type_id: string
  parent_id: string | null
  name: string
  code: string | null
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
export type LocationPath = { country: Country; locations: LocationSummary[] }
export type LocationTreeNode = LocationSummary & {
  children: LocationTreeNode[]
}
export type CountryInput = Pick<
  Country,
  | "name"
  | "official_name"
  | "iso2"
  | "iso3"
  | "numeric_code"
  | "structured_locations_enabled"
> & { is_active?: boolean }
export type CountryUpdate = Omit<CountryInput, "is_active">
export type LocationTypeInput = Pick<
  LocationType,
  | "country_id"
  | "name"
  | "code"
  | "category"
  | "level_order"
  | "is_required"
  | "sort_order"
> & { is_active?: boolean }
export type LocationTypeUpdate = Omit<
  LocationTypeInput,
  "country_id" | "is_active"
>
export type LocationInput = Pick<
  LocationSummary,
  "country_id" | "location_type_id" | "parent_id" | "name" | "code"
> & {
  local_name: string | null
  latitude: number | null
  longitude: number | null
  sort_order: number
  is_active?: boolean
}
export type LocationUpdate = Omit<
  LocationInput,
  "country_id" | "location_type_id" | "parent_id" | "is_active"
>
export type CountryFilters = PaginationParams & {
  search?: string
  structured_only?: boolean
  structured_locations_enabled?: boolean
  is_active?: boolean
  include_inactive?: boolean
  sort?: "name" | "-name" | "iso2" | "-iso2" | "created_at" | "-created_at"
}
export type TypeFilters = PaginationParams & {
  country_id?: string
  search?: string
  category?: LocationCategory
  level_order?: number
  is_active?: boolean
  include_inactive?: boolean
}
export type LocationFilters = PaginationParams & {
  country_id?: string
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
  country_id?: string
  location_type_code?: string
  parent_id?: string
  limit?: number
}
export type TreeFilters = {
  country_id: string
  root_id?: string
  max_depth?: number
  include_inactive?: boolean
}
export type StatusFilter = "active" | "inactive" | "all"
