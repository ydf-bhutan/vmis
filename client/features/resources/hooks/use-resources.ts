"use client"

import { useInfiniteQuery, useQuery } from "@tanstack/react-query"

import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { ApiError } from "@/lib/api/http"
import {
  getManagedResource,
  getResourceFilterCategories,
  getResourceOptions,
  listManagedResources,
} from "../api/resources-api"
import type { ResourceFilters } from "../types/resource"

export const resourceKeys = { all: ["managed-resources"] as const }

function retry(count: number, error: Error) {
  return (
    !(
      error instanceof ApiError &&
      [401, 403, 404, 409, 422].includes(error.status)
    ) && count < 2
  )
}

export function useManagedResources(filters: ResourceFilters, enabled = true) {
  const owner = useCurrentUser().data?.id
  return useQuery({
    queryKey: [...resourceKeys.all, owner, "list", filters],
    queryFn: ({ signal }) => listManagedResources(filters, signal),
    enabled: Boolean(owner && enabled),
    retry,
  })
}

export function useInfiniteManagedResources(
  filters: ResourceFilters,
  enabled = true
) {
  const owner = useCurrentUser().data?.id
  const listFilters = { ...filters, page: 1 }
  return useInfiniteQuery({
    queryKey: [...resourceKeys.all, owner, "infinite-list", listFilters],
    queryFn: ({ pageParam, signal }) =>
      listManagedResources({ ...filters, page: pageParam }, signal),
    initialPageParam: 1,
    getNextPageParam: (lastPage) =>
      lastPage.meta.has_next ? lastPage.meta.page + 1 : undefined,
    enabled: Boolean(owner && enabled),
    retry,
  })
}

export function useManagedResource(id?: string) {
  const owner = useCurrentUser().data?.id
  return useQuery({
    queryKey: [...resourceKeys.all, owner, "detail", id],
    queryFn: ({ signal }) => getManagedResource(id!, signal),
    enabled: Boolean(owner && id),
    retry,
  })
}

export function useResourceOptions(enabled = true) {
  const owner = useCurrentUser().data?.id
  return useQuery({
    queryKey: [...resourceKeys.all, owner, "options"],
    queryFn: ({ signal }) => getResourceOptions(signal),
    enabled: Boolean(owner && enabled),
    retry,
  })
}

export function useResourceFilterCategories(search: string, enabled = true) {
  const owner = useCurrentUser().data?.id
  return useInfiniteQuery({
    queryKey: [...resourceKeys.all, owner, "filter-categories", search],
    queryFn: ({ pageParam, signal }) =>
      getResourceFilterCategories(pageParam, search, signal),
    initialPageParam: 1,
    getNextPageParam: (lastPage) =>
      lastPage.meta.has_next ? lastPage.meta.page + 1 : undefined,
    enabled: Boolean(owner && enabled),
    retry,
  })
}
