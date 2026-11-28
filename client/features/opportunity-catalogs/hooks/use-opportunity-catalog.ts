"use client"

import { useEffect, useState } from "react"
import { useQuery } from "@tanstack/react-query"

import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { ApiError } from "@/lib/api/http"
import {
  getOpportunityCatalogRecord,
  listOpportunityCatalog,
  opportunityCatalogKeys,
  type OpportunityCatalogFilters,
  type OpportunityCatalogKind,
} from "../api/catalog-api"

export function useDebouncedCatalogSearch(value: string) {
  const [debounced, setDebounced] = useState(value)
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value.trim()), 350)
    return () => clearTimeout(timer)
  }, [value])
  return debounced
}

export function useOpportunityCatalog(
  kind: OpportunityCatalogKind,
  filters: OpportunityCatalogFilters
) {
  const ownerId = useCurrentUser().data?.id
  return useQuery({
    queryKey: opportunityCatalogKeys.list(kind, filters, ownerId),
    queryFn: ({ signal }) => listOpportunityCatalog(kind, filters, signal),
    enabled: Boolean(ownerId),
    retry: retryCatalogQuery,
  })
}

export function useOpportunityCatalogRecord<T extends { id: string } = Awaited<ReturnType<typeof getOpportunityCatalogRecord>>>(
  kind: OpportunityCatalogKind,
  id?: string
) {
  const ownerId = useCurrentUser().data?.id
  return useQuery<T>({
    queryKey: opportunityCatalogKeys.detail(kind, id ?? "", ownerId),
    queryFn: async ({ signal }) => await getOpportunityCatalogRecord(kind, id!, signal) as unknown as T,
    enabled: Boolean(id && ownerId),
    retry: retryCatalogQuery,
  })
}

function retryCatalogQuery(failureCount: number, error: Error) {
  if (
    error instanceof ApiError &&
    [401, 403, 404, 409, 422].includes(error.status)
  ) {
    return false
  }
  return failureCount < 2
}
