"use client"
import { useQuery } from "@tanstack/react-query"
import * as api from "@/features/locations/api/admin-locations-api"
import { locationKeys as keys } from "@/features/locations/api/query-keys"
import type { TypeFilters, LocationFilters } from "@/features/locations/types"

export const useAdminLocationTypes = (params: TypeFilters, enabled = true) =>
  useQuery({
    queryKey: [...keys.adminTypes, "list", params],
    queryFn: ({ signal }) => api.getAdminTypes(params, signal),
    enabled,
  })
export const useAdminTypeOptions = (inactive = false) =>
  useQuery({
    queryKey: [...keys.adminTypes, "options", inactive],
    queryFn: ({ signal }) => api.getAdminTypeOptions(inactive, signal),
  })
export const useParentRules = (inactive = false) =>
  useQuery({
    queryKey: [...keys.adminRules, inactive],
    queryFn: ({ signal }) => api.getParentRules(inactive, signal),
  })
export const useAdminLocations = (params: LocationFilters, enabled = true) =>
  useQuery({
    queryKey: [...keys.adminAreas, "list", params],
    queryFn: ({ signal }) => api.getAdminLocations(params, signal),
    enabled,
  })
export const useAdminLocation = (id: string) =>
  useQuery({
    queryKey: [...keys.adminAreas, "detail", id],
    queryFn: ({ signal }) => api.getAdminLocation(id, signal),
    enabled: Boolean(id),
  })
export const useAdminChildren = (
  id: string,
  params: Pick<
    LocationFilters,
    "page" | "page_size" | "include_inactive" | "type_code" | "search"
  >,
  enabled = true
) =>
  useQuery({
    queryKey: [...keys.adminAreas, "children", id, params],
    queryFn: ({ signal }) => api.getAdminChildren(id, params, signal),
    enabled: Boolean(id) && enabled,
    staleTime: 60_000,
  })
