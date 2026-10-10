import { apiRequest } from "@/lib/api/http"
import type {
  ApiResponse,
  PaginatedApiResponse,
  PaginationParams,
} from "@/lib/api/types"
import { queryString } from "@/features/locations/lib/location-utils"
import type {
  Country,
  CountryFilters,
  CountryHierarchy,
  LocationType,
  LocationSummary,
  LocationPath,
  LocationSearchFilters,
  PublicChildrenFilters,
} from "@/features/locations/types"

const base = "/api/v1/locations"
export const getCountries = (
  filters: Pick<
    CountryFilters,
    "search" | "structured_only" | "page" | "page_size"
  > = {},
  signal?: AbortSignal
) =>
  apiRequest<PaginatedApiResponse<Country>>(
    `${base}/countries${queryString(filters)}`,
    { signal }
  )
export const getCountry = async (id: string, signal?: AbortSignal) =>
  (
    await apiRequest<ApiResponse<Country>>(
      `${base}/countries/${encodeURIComponent(id)}`,
      { signal }
    )
  ).data
export const getCountryTypes = async (id: string, signal?: AbortSignal) =>
  (
    await apiRequest<ApiResponse<LocationType[]>>(
      `${base}/countries/${encodeURIComponent(id)}/types`,
      { signal }
    )
  ).data
export const getCountryHierarchy = async (id: string, signal?: AbortSignal) =>
  (
    await apiRequest<ApiResponse<CountryHierarchy>>(
      `${base}/countries/${encodeURIComponent(id)}/hierarchy`,
      { signal }
    )
  ).data
export const getRootLocations = (
  countryId: string,
  params: PaginationParams = {},
  signal?: AbortSignal
) =>
  apiRequest<PaginatedApiResponse<LocationSummary>>(
    `${base}/roots${queryString({ country_id: countryId, ...params })}`,
    { signal }
  )
export const getLocationChildren = (
  id: string,
  params: PublicChildrenFilters = {},
  signal?: AbortSignal
) =>
  apiRequest<PaginatedApiResponse<LocationSummary>>(
    `${base}/${encodeURIComponent(id)}/children${queryString(params)}`,
    { signal }
  )
export const getLocationPath = async (id: string, signal?: AbortSignal) =>
  (
    await apiRequest<ApiResponse<LocationPath>>(
      `${base}/${encodeURIComponent(id)}/path`,
      { signal }
    )
  ).data
export const searchLocations = async (
  params: LocationSearchFilters,
  signal?: AbortSignal
) =>
  (
    await apiRequest<ApiResponse<LocationSummary[]>>(
      `${base}/search${queryString(params)}`,
      { signal }
    )
  ).data

// Only the small country catalog is collected for selectors; location lists stay paginated.
export async function getCountryOptions(
  structuredOnly = false,
  signal?: AbortSignal
) {
  const rows: Country[] = []
  for (let page = 1; ; page++) {
    const result = await getCountries(
      { page, page_size: 100, structured_only: structuredOnly },
      signal
    )
    rows.push(...result.data)
    if (!result.meta.has_next) return rows
  }
}
