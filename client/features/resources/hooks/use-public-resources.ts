"use client"

import { useInfiniteQuery, useQuery } from "@tanstack/react-query"
import { ApiError } from "@/lib/api/http"
import {
  getPublicResource,
  listPublicResources,
  publicResourceCategories,
  publicResourcePreview,
  type PublicResourceFilters,
} from "../api/public-resources-api"

export const publicResourceKeys = { all: ["public-resources"] as const }
const retry = (count: number, error: Error) =>
  !(error instanceof ApiError && error.status < 500) && count < 2

export function usePublicResources(filters: PublicResourceFilters) {
  return useInfiniteQuery({
    queryKey: [...publicResourceKeys.all, "list", filters],
    queryFn: ({ pageParam, signal }) =>
      listPublicResources(filters, pageParam, signal),
    initialPageParam: 1,
    getNextPageParam: (last) =>
      last.meta.has_next ? last.meta.page + 1 : undefined,
    retry,
  })
}

export function usePublicResource(id: string, enabled = true) {
  return useQuery({
    queryKey: [...publicResourceKeys.all, "detail", id],
    queryFn: ({ signal }) => getPublicResource(id, signal),
    enabled: Boolean(id) && enabled,
    retry,
  })
}

export function usePublicResourcePreview(
  resourceId: string,
  attachmentId: string,
  enabled = true
) {
  return useQuery({
    queryKey: [...publicResourceKeys.all, "preview", resourceId, attachmentId],
    queryFn: () => publicResourcePreview(resourceId, attachmentId),
    enabled: Boolean(resourceId && attachmentId) && enabled,
    staleTime: 4 * 60 * 1000,
    retry,
  })
}

export function usePublicResourceCategories(enabled: boolean) {
  return useInfiniteQuery({
    queryKey: [...publicResourceKeys.all, "categories"],
    queryFn: ({ pageParam, signal }) =>
      publicResourceCategories(pageParam, signal),
    initialPageParam: 1,
    getNextPageParam: (last) =>
      last.meta.has_next ? last.meta.page + 1 : undefined,
    enabled,
    retry,
  })
}
