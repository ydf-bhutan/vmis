import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import { queryString } from "@/features/locations/lib/location-utils"
import type {
  Country,
  CountryFilters,
  CountryInput,
  CountryUpdate,
  LocationType,
  TypeFilters,
  LocationTypeInput,
  LocationTypeUpdate,
  ParentRule,
  Location,
  LocationSummary,
  LocationInput,
  LocationUpdate,
  LocationFilters,
  LocationTreeNode,
  TreeFilters,
} from "@/features/locations/types"

const base = "/api/v1/admin/locations"
const recordPath = (kind: "countries" | "types" | "areas", id: string) =>
  `${base}${kind === "areas" ? "" : `/${kind}`}/${encodeURIComponent(id)}`
const write = async <T>(path: string, method: string, data?: unknown) =>
  (
    await authenticatedApiRequest<ApiResponse<T>>(path, {
      method,
      ...(data === undefined ? {} : { body: JSON.stringify(data) }),
    })
  ).data
export const getAdminCountries = (
  params: CountryFilters = {},
  signal?: AbortSignal
) =>
  authenticatedApiRequest<PaginatedApiResponse<Country>>(
    `${base}/countries${queryString(params)}`,
    { signal }
  )
export const getAdminCountry = async (id: string, signal?: AbortSignal) =>
  (
    await authenticatedApiRequest<ApiResponse<Country>>(
      recordPath("countries", id),
      { signal }
    )
  ).data
export const createCountry = (data: CountryInput) =>
  write<Country>(`${base}/countries`, "POST", data)
export const updateCountry = (id: string, data: CountryUpdate) =>
  write<Country>(recordPath("countries", id), "PATCH", data)
export const getAdminTypes = (params: TypeFilters = {}, signal?: AbortSignal) =>
  authenticatedApiRequest<PaginatedApiResponse<LocationType>>(
    `${base}/types${queryString(params)}`,
    { signal }
  )
export const getAdminType = async (id: string, signal?: AbortSignal) =>
  (
    await authenticatedApiRequest<ApiResponse<LocationType>>(
      recordPath("types", id),
      { signal }
    )
  ).data
export const createLocationType = (data: LocationTypeInput) =>
  write<LocationType>(`${base}/types`, "POST", data)
export const updateLocationType = (id: string, data: LocationTypeUpdate) =>
  write<LocationType>(recordPath("types", id), "PATCH", data)
export const getParentRules = async (
  countryId: string,
  includeInactive = false,
  signal?: AbortSignal
) =>
  (
    await authenticatedApiRequest<ApiResponse<ParentRule[]>>(
      `${base}/parent-rules${queryString({ country_id: countryId, include_inactive: includeInactive })}`,
      { signal }
    )
  ).data
export const createParentRule = (
  data: Pick<ParentRule, "parent_type_id" | "child_type_id">
) => write<ParentRule>(`${base}/parent-rules`, "POST", data)
export const deleteParentRule = (parentId: string, childId: string) =>
  write<null>(
    `${base}/parent-rules/${encodeURIComponent(parentId)}/${encodeURIComponent(childId)}`,
    "DELETE"
  )
export const deleteRecord = (
  resource: "countries" | "types" | "areas",
  id: string
) => write<null>(recordPath(resource, id), "DELETE")
export const getAdminLocations = (
  params: LocationFilters = {},
  signal?: AbortSignal
) =>
  authenticatedApiRequest<PaginatedApiResponse<LocationSummary>>(
    `${base}${queryString(params)}`,
    { signal }
  )
export const getAdminLocation = async (id: string, signal?: AbortSignal) =>
  (
    await authenticatedApiRequest<ApiResponse<Location>>(
      recordPath("areas", id),
      { signal }
    )
  ).data
export const createLocation = (data: LocationInput) =>
  write<Location>(base, "POST", data)
export const updateLocation = (id: string, data: LocationUpdate) =>
  write<Location>(recordPath("areas", id), "PATCH", data)
export const moveLocation = (id: string, parentId: string | null) =>
  write<Location>(`${recordPath("areas", id)}/move`, "POST", {
    parent_id: parentId,
  })
export const setRecordActive = (
  kind: "countries" | "types" | "areas",
  id: string,
  active: boolean,
  cascade = false
) =>
  write<Country | LocationType | Location>(
    `${recordPath(kind, id)}/${active ? "activate" : "deactivate"}${!active && kind === "areas" ? queryString({ cascade }) : ""}`,
    "POST"
  )
export const getAdminChildren = (
  id: string,
  params: Pick<
    LocationFilters,
    "page" | "page_size" | "include_inactive" | "type_code" | "search"
  > = {},
  signal?: AbortSignal
) =>
  authenticatedApiRequest<PaginatedApiResponse<LocationSummary>>(
    `${recordPath("areas", id)}/children${queryString(params)}`,
    { signal }
  )
export const getLocationTree = async (
  params: TreeFilters,
  signal?: AbortSignal
) =>
  (
    await authenticatedApiRequest<ApiResponse<LocationTreeNode[]>>(
      `${base}/tree${queryString(params)}`,
      { signal }
    )
  ).data
export const getLocationDescendants = async (
  id: string,
  params: { max_depth?: number; include_inactive?: boolean } = {},
  signal?: AbortSignal
) =>
  (
    await authenticatedApiRequest<ApiResponse<LocationSummary[]>>(
      `${recordPath("areas", id)}/descendants${queryString(params)}`,
      { signal }
    )
  ).data
export async function getAdminCountryOptions(
  includeInactive = false,
  signal?: AbortSignal
) {
  const rows: Country[] = []
  for (let page = 1; ; page++) {
    const result = await getAdminCountries(
      { page, page_size: 100, include_inactive: includeInactive },
      signal
    )
    rows.push(...result.data)
    if (!result.meta.has_next) return rows
  }
}
export async function getAdminTypeOptions(
  countryId: string,
  includeInactive = false,
  signal?: AbortSignal
) {
  const rows: LocationType[] = []
  for (let page = 1; ; page++) {
    const result = await getAdminTypes(
      {
        country_id: countryId,
        page,
        page_size: 100,
        include_inactive: includeInactive,
      },
      signal
    )
    rows.push(...result.data)
    if (!result.meta.has_next) return rows
  }
}
