import { apiRequest } from "@/lib/api/http"
import type {
  ApiResponse,
  PaginatedApiResponse,
  PaginationParams,
} from "@/lib/api/types"
import { queryString } from "@/features/locations/lib/location-utils"
import type {
  LocationHierarchy,
  LocationSummary,
  LocationPath,
  LocationSearchFilters,
  PublicChildrenFilters,
} from "@/features/locations/types"

const base = "/api/v1/locations"
export const getLocationHierarchy = async (signal?: AbortSignal) =>
  (
    await apiRequest<ApiResponse<LocationHierarchy>>(`${base}/hierarchy`, {
      signal,
    })
  ).data
export const getRootLocations = (
  params: PaginationParams = {},
  signal?: AbortSignal
) =>
  apiRequest<PaginatedApiResponse<LocationSummary>>(
    `${base}/roots${queryString(params)}`,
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
