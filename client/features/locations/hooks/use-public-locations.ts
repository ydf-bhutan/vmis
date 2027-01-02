"use client"
import { useQuery } from "@tanstack/react-query"
import * as api from "@/features/locations/api/locations-api"
import { locationKeys as keys } from "@/features/locations/api/query-keys"
import type {
  LocationSearchFilters,
  PublicChildrenFilters,
} from "@/features/locations/types"
import type { PaginationParams } from "@/lib/api/types"

export const useLocationHierarchy = () =>
  useQuery({
    queryKey: keys.publicStructure,
    queryFn: ({ signal }) => api.getLocationHierarchy(signal),
    staleTime: 300_000,
  })
export const useRootLocations = (
  params: PaginationParams = {},
  enabled = true
) =>
  useQuery({
    queryKey: [...keys.publicAreas, "roots", params],
    queryFn: ({ signal }) => api.getRootLocations(params, signal),
    enabled,
  })
export const useLocationChildren = (
  id: string,
  params: PublicChildrenFilters = {},
  enabled = true
) =>
  useQuery({
    queryKey: [...keys.publicAreas, "children", id, params],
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
    queryKey: [...keys.publicAreas, "search", params],
    queryFn: ({ signal }) => api.searchLocations(params, signal),
    enabled: Boolean(params.q.trim()) && enabled,
  })
