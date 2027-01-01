"use client"

import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query"
import { toast } from "sonner"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { ApiError } from "@/lib/api/http"
import {
  getKnowledge,
  getKnowledgeOptions,
  getKnowledgeText,
  listKnowledge,
  listKnowledgeSections,
} from "../api/knowledge-api"
import type { KnowledgeFilters, KnowledgeSummary } from "../types/knowledge"

export const knowledgeKeys = { all: ["knowledge"] as const }
/** Reading usually takes seconds, so the page looks again soon. */
const WATCH_MS = 3000

export function retry(count: number, error: Error) {
  return (
    !(
      error instanceof ApiError &&
      [401, 403, 404, 409, 422].includes(error.status)
    ) && count < 2
  )
}

const isReading = (row: Pick<KnowledgeSummary, "latest_version">) =>
  row.latest_version.status === "PROCESSING"

export function useKnowledgeList(filters: KnowledgeFilters) {
  const owner = useCurrentUser().data?.id
  return useQuery({
    queryKey: [...knowledgeKeys.all, owner, "list", filters],
    queryFn: ({ signal }) => listKnowledge(filters, signal),
    enabled: Boolean(owner),
    placeholderData: keepPreviousData,
    refetchInterval: ({ state }) =>
      state.data?.data.some(isReading) ? WATCH_MS : false,
    retry,
  })
}

export function useKnowledge(id: string) {
  const owner = useCurrentUser().data?.id
  return useQuery({
    queryKey: [...knowledgeKeys.all, owner, "detail", id],
    queryFn: ({ signal }) => getKnowledge(id, signal),
    enabled: Boolean(owner),
    refetchInterval: ({ state }) =>
      state.data && isReading(state.data) ? WATCH_MS : false,
    retry,
  })
}

export function useKnowledgeOptions() {
  const owner = useCurrentUser().data?.id
  return useQuery({
    queryKey: [...knowledgeKeys.all, owner, "options"],
    queryFn: ({ signal }) => getKnowledgeOptions(signal),
    enabled: Boolean(owner),
    retry,
  })
}

export function useKnowledgeSections(
  id: string,
  versionId: string,
  readAt: string | null,
  page: number
) {
  const owner = useCurrentUser().data?.id
  return useQuery({
    // The text changes when a version is read again, for example after renaming.
    queryKey: [
      ...knowledgeKeys.all,
      owner,
      "sections",
      id,
      versionId,
      readAt,
      page,
    ],
    queryFn: ({ signal }) => listKnowledgeSections(id, versionId, page, signal),
    enabled: Boolean(owner && versionId),
    placeholderData: keepPreviousData,
    retry,
  })
}

export function useKnowledgeText(id: string, versionId?: string) {
  const owner = useCurrentUser().data?.id
  return useQuery({
    queryKey: [...knowledgeKeys.all, owner, "text", id, versionId],
    queryFn: ({ signal }) => getKnowledgeText(id, versionId!, signal),
    enabled: Boolean(owner && versionId),
    staleTime: Infinity,
    retry,
  })
}

/** Runs a change, reports it and refreshes every Knowledge Base view. */
export function useKnowledgeAction<T, Result>(
  run: (input: T) => Promise<Result>,
  success: string,
  onDone?: (result: Result) => void
) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: run,
    onSuccess: async (result) => {
      toast.success(success)
      onDone?.(result)
      await client.invalidateQueries({ queryKey: knowledgeKeys.all })
    },
    onError: (error) => toast.error(error.message),
  })
}
