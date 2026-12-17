"use client"

import { useInfiniteQuery, useQuery } from "@tanstack/react-query"
import { ApiError } from "@/lib/api/http"
import { validateDownloadUrl } from "@/features/management/lib/workflow"
import {
  getPublicResource,
  listPublicResources,
  publicResourceCategories,
  publicResourcePreview,
  type PublicResourceFilters,
} from "../api/public-resources-api"
import type { PublicResource } from "../types/resource"

export const publicResourceKeys = { all: ["public-resources"] as const }
const retry = (count: number, error: Error) =>
  !(error instanceof ApiError && error.status < 500) && count < 2

export function usePublicResources(
  filters: PublicResourceFilters,
  initialResources?: Awaited<ReturnType<typeof listPublicResources>>
) {
  return useInfiniteQuery({
    queryKey: [...publicResourceKeys.all, "list", filters],
    queryFn: ({ pageParam, signal }) =>
      listPublicResources(filters, pageParam, signal),
    initialPageParam: 1,
    initialData: initialResources
      ? { pages: [initialResources], pageParams: [1] }
      : undefined,
    getNextPageParam: (last) =>
      last.meta.has_next ? last.meta.page + 1 : undefined,
    retry,
  })
}

export function usePublicResource(
  id: string,
  enabled = true,
  initialResource?: PublicResource
) {
  return useQuery({
    queryKey: [...publicResourceKeys.all, "detail", id],
    queryFn: ({ signal }) => getPublicResource(id, signal),
    initialData: initialResource,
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
    queryFn: async ({ signal }) => {
      const preview = await publicResourcePreview(
        resourceId,
        attachmentId,
        signal
      )
      return {
        ...preview,
        download_url: validateDownloadUrl(preview.download_url),
      }
    },
    enabled: Boolean(resourceId && attachmentId) && enabled,
    staleTime: ({ state }) => {
      if (!state.data) return 0
      const expiresIn = Date.parse(state.data.expires_at) - state.dataUpdatedAt
      return Number.isFinite(expiresIn)
        ? Math.min(4 * 60_000, Math.max(0, expiresIn - 5_000))
        : 0
    },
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
