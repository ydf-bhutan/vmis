"use client"

import { useQuery } from "@tanstack/react-query"

import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { ApiError } from "@/lib/api/http"
import {
  getManagedResource,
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

export function useManagedResources(filters: ResourceFilters) {
  const owner = useCurrentUser().data?.id
  return useQuery({
    queryKey: [...resourceKeys.all, owner, "list", filters],
    queryFn: ({ signal }) => listManagedResources(filters, signal),
    enabled: Boolean(owner),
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
