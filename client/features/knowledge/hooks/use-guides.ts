"use client"

import { keepPreviousData, useQuery } from "@tanstack/react-query"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { getGuide, listGuides } from "../api/guide-api"
import type { GuideFilters } from "../types/guide"
import { knowledgeKeys, retry } from "./use-knowledge"

export function useGuides(filters: GuideFilters) {
  const owner = useCurrentUser().data?.id
  return useQuery({
    queryKey: [...knowledgeKeys.all, owner, "guides", filters],
    queryFn: ({ signal }) => listGuides(filters, signal),
    enabled: Boolean(owner),
    placeholderData: keepPreviousData,
    retry,
  })
}

export function useGuide(id: string) {
  const owner = useCurrentUser().data?.id
  return useQuery({
    queryKey: [...knowledgeKeys.all, owner, "guide", id],
    queryFn: ({ signal }) => getGuide(id, signal),
    enabled: Boolean(owner),
    retry,
  })
}
