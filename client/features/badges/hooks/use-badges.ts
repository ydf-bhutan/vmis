"use client"

import { useQuery } from "@tanstack/react-query"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { ApiError } from "@/lib/api/http"
import {
  badgeArtwork,
  badgeOptions,
  getBadgeRule,
  listBadgeRules,
} from "../api/badges-api"
import type { BadgeFilters } from "../types/badge-rule"

export const badgeKeys = { all: ["badge-rules"] as const }
function retry(count: number, error: Error) {
  return (
    !(
      error instanceof ApiError &&
      [401, 403, 404, 409, 422].includes(error.status)
    ) && count < 2
  )
}
export function useBadgeRules(filters: BadgeFilters) {
  const owner = useCurrentUser().data?.id
  return useQuery({
    queryKey: [...badgeKeys.all, owner, "list", filters],
    queryFn: ({ signal }) => listBadgeRules(filters, signal),
    enabled: Boolean(owner),
    retry,
  })
}
export function useBadgeRule(id?: string) {
  const owner = useCurrentUser().data?.id
  return useQuery({
    queryKey: [...badgeKeys.all, owner, "detail", id],
    queryFn: ({ signal }) => getBadgeRule(id!, signal),
    enabled: Boolean(owner && id),
    retry,
  })
}
export function useBadgeOptions() {
  const owner = useCurrentUser().data?.id
  return useQuery({
    queryKey: [...badgeKeys.all, owner, "options"],
    queryFn: ({ signal }) => badgeOptions(signal),
    enabled: Boolean(owner),
    retry,
  })
}
export function useBadgeArtwork(id: string, fileId?: string | null) {
  const owner = useCurrentUser().data?.id
  return useQuery({
    queryKey: [...badgeKeys.all, owner, "artwork", id, fileId],
    queryFn: ({ signal }) => badgeArtwork(id, signal),
    enabled: Boolean(owner && fileId),
    staleTime: 30000,
    refetchInterval: 60000,
    retry,
  })
}
