"use client"
import { useQuery } from "@tanstack/react-query"
import * as api from "@/features/locations/api/admin-locations-api"
import { locationKeys as keys } from "@/features/locations/api/query-keys"
import type {
  CountryFilters,
  TypeFilters,
  LocationFilters,
} from "@/features/locations/types"

export const useAdminCountries = (params: CountryFilters = {}) =>
  useQuery({
    queryKey: [...keys.adminCountries, "list", params],
    queryFn: ({ signal }) => api.getAdminCountries(params, signal),
  })
export const useAdminCountryOptions = (inactive = false) =>
  useQuery({
    queryKey: [...keys.adminCountries, "options", inactive],
    queryFn: ({ signal }) => api.getAdminCountryOptions(inactive, signal),
  })
export const useAdminLocationTypes = (params: TypeFilters, enabled = true) =>
  useQuery({
    queryKey: [...keys.adminTypes(params.country_id ?? ""), "list", params],
    queryFn: ({ signal }) => api.getAdminTypes(params, signal),
    enabled: Boolean(params.country_id) && enabled,
  })
export const useAdminTypeOptions = (countryId: string, inactive = false) =>
  useQuery({
    queryKey: [...keys.adminTypes(countryId), "options", inactive],
    queryFn: ({ signal }) =>
      api.getAdminTypeOptions(countryId, inactive, signal),
    enabled: Boolean(countryId),
  })
export const useParentRules = (countryId: string, inactive = false) =>
  useQuery({
    queryKey: [...keys.adminRules(countryId), inactive],
    queryFn: ({ signal }) => api.getParentRules(countryId, inactive, signal),
    enabled: Boolean(countryId),
  })
export const useAdminLocations = (params: LocationFilters, enabled = true) =>
  useQuery({
    queryKey: [...keys.adminAreas(params.country_id ?? ""), "list", params],
    queryFn: ({ signal }) => api.getAdminLocations(params, signal),
    enabled: Boolean(params.country_id) && enabled,
  })
export const useAdminLocation = (countryId: string, id: string) =>
  useQuery({
    queryKey: [...keys.adminAreas(countryId), "detail", id],
    queryFn: ({ signal }) => api.getAdminLocation(id, signal),
    enabled: Boolean(id),
  })
export const useAdminChildren = (
  countryId: string,
  id: string,
  params: Pick<
    LocationFilters,
    "page" | "page_size" | "include_inactive" | "type_code" | "search"
  >,
  enabled = true
) =>
  useQuery({
    queryKey: [...keys.adminAreas(countryId), "children", id, params],
    queryFn: ({ signal }) => api.getAdminChildren(id, params, signal),
    enabled: Boolean(id) && enabled,
    staleTime: 60_000,
  })
