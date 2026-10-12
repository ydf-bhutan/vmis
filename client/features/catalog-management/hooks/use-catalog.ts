"use client"

import { useEffect, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { ApiError } from "@/lib/api/http"
import {
  catalogKeys,
  getCatalogRecord,
  listCatalog,
  type CatalogFilters,
} from "../api/catalog-api"
import type { CatalogKind } from "../types/catalog"

export function useDebouncedSearch(value: string) {
  const [debounced, setDebounced] = useState(value)
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), 350)
    return () => clearTimeout(timer)
  }, [value])
  return debounced
}

export function useCatalog(kind: CatalogKind, filters: CatalogFilters) {
  const ownerId = useCurrentUser().data?.id
  return useQuery({
    queryKey: catalogKeys.list(kind, filters, ownerId),
    queryFn: ({ signal }) => listCatalog(kind, filters, signal),
    enabled: Boolean(ownerId),
    retry: retryCatalogQuery,
  })
}

export function useCatalogRecord(kind: CatalogKind, id?: string) {
  const ownerId = useCurrentUser().data?.id
  return useQuery({
    queryKey: catalogKeys.detail(kind, id ?? "", ownerId),
    queryFn: ({ signal }) => getCatalogRecord(kind, id!, signal),
    enabled: Boolean(id && ownerId),
    retry: retryCatalogQuery,
  })
}

function retryCatalogQuery(failureCount: number, error: Error) {
  if (
    error instanceof ApiError &&
    [401, 403, 404, 409, 422].includes(error.status)
  )
    return false
  return failureCount < 2
}
