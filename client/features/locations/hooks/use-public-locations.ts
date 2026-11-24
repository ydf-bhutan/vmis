"use client"
import { useQuery } from "@tanstack/react-query"
import * as api from "@/features/locations/api/locations-api"
import { locationKeys as keys } from "@/features/locations/api/query-keys"
import type {
  CountryFilters,
  LocationSearchFilters,
  PublicChildrenFilters,
} from "@/features/locations/types"
import type { PaginationParams } from "@/lib/api/types"

export const useCountries = (
  params: Pick<
    CountryFilters,
    "search" | "structured_only" | "page" | "page_size"
  > = {}
) =>
  useQuery({
    queryKey: [...keys.publicCountries, "list", params],
    queryFn: ({ signal }) => api.getCountries(params, signal),
  })
export const useCountryOptions = (structuredOnly = false, enabled = true) =>
  useQuery({
    queryKey: keys.countryOptions(structuredOnly),
    queryFn: ({ signal }) => api.getCountryOptions(structuredOnly, signal),
    staleTime: 300_000,
    enabled,
  })
export const useCountry = (id: string) =>
  useQuery({
    queryKey: keys.country(id),
    queryFn: ({ signal }) => api.getCountry(id, signal),
    enabled: Boolean(id),
  })
export const useCountryLocationTypes = (id: string) =>
  useQuery({
    queryKey: [...keys.publicStructure(id), "types"],
    queryFn: ({ signal }) => api.getCountryTypes(id, signal),
    enabled: Boolean(id),
  })
export const useCountryHierarchy = (id: string) =>
  useQuery({
    queryKey: [...keys.publicStructure(id), "hierarchy"],
    queryFn: ({ signal }) => api.getCountryHierarchy(id, signal),
    enabled: Boolean(id),
  })
export const useRootLocations = (
  countryId: string,
  params: PaginationParams = {},
  enabled = true
) =>
  useQuery({
    queryKey: [...keys.publicAreas(countryId), "roots", params],
    queryFn: ({ signal }) => api.getRootLocations(countryId, params, signal),
    enabled: Boolean(countryId) && enabled,
  })
export const useLocationChildren = (
  countryId: string,
  id: string,
  params: PublicChildrenFilters = {},
  enabled = true
) =>
  useQuery({
    queryKey: [...keys.publicAreas(countryId), "children", id, params],
    queryFn: ({ signal }) => api.getLocationChildren(id, params, signal),
    enabled: Boolean(id) && enabled,
  })
export const useLocationPath = (id: string) =>
  useQuery({
    queryKey: [...keys.paths, id],
    queryFn: ({ signal }) => api.getLocationPath(id, signal),
    enabled: Boolean(id),
  })
export const useLocationSearch = (
  params: LocationSearchFilters,
  enabled = true
) =>
  useQuery({
    queryKey: [...keys.publicAreas(params.country_id ?? ""), "search", params],
    queryFn: ({ signal }) => api.searchLocations(params, signal),
    enabled: Boolean(params.q.trim()) && enabled,
  })
