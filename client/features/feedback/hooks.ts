"use client"

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import {
  getFeedbackAnalytics,
  getFeedbackForm,
  getFeedbackSettings,
  getFeedbackSubmission,
  listFeedbackSubmissions,
  listQualitativeFeedback,
  listMyFeedbackSubmissions,
  getMyFeedbackSubmission,
  submitFeedback,
} from "./api"
import { recordPromptSubmission } from "./prompt-state"
import type {
  FeedbackFilters,
  FeedbackForm,
  QualitativeFeedbackFilters,
} from "./types"

export const feedbackKeys = ["overall-feedback"] as const

function useAccountId() {
  return useCurrentUser().data?.id ?? "anonymous"
}

export function useFeedbackForm({ refreshWhileOpen = true } = {}) {
  const accountId = useAccountId()
  return useQuery({
    queryKey: [...feedbackKeys, accountId, "form"],
    queryFn: ({ signal }) => getFeedbackForm(signal),
    refetchOnMount: "always",
    refetchOnWindowFocus: refreshWhileOpen,
    refetchOnReconnect: refreshWhileOpen,
  })
}

export function useSubmitFeedback(form: FeedbackForm, onSubmitted: () => void) {
  const accountId = useAccountId()
  const cache = useQueryClient()
  return useMutation({
    mutationFn: submitFeedback,
    onSuccess: () => {
      onSubmitted()
      void recordPromptSubmission(accountId, form.version)
      const queryKey = [...feedbackKeys, accountId] as const
      cache.setQueryData<FeedbackForm>([...queryKey, "form"], (current) =>
        current?.id === form.id ? { ...current, has_submitted: true } : current
      )
      void cache.invalidateQueries({ queryKey })
    },
  })
}

export function useFeedbackSubmissions(filters: FeedbackFilters) {
  const accountId = useAccountId()
  return useQuery({
    queryKey: [...feedbackKeys, accountId, "submissions", filters],
    queryFn: ({ signal }) => listFeedbackSubmissions(filters, signal),
  })
}

export function useFeedbackSubmission(id: string | null) {
  const accountId = useAccountId()
  return useQuery({
    queryKey: [...feedbackKeys, accountId, "submission", id],
    queryFn: ({ signal }) => getFeedbackSubmission(id!, signal),
    enabled: Boolean(id),
  })
}

export function useFeedbackAnalytics(
  filters?: Parameters<typeof getFeedbackAnalytics>[0]
) {
  const accountId = useAccountId()
  return useQuery({
    queryKey: [...feedbackKeys, accountId, "analytics", filters],
    queryFn: ({ signal }) => getFeedbackAnalytics(filters, signal),
  })
}

export function useMyFeedbackSubmissions(page: number) {
  const accountId = useAccountId()
  return useQuery({
    queryKey: [...feedbackKeys, accountId, "mine", page],
    queryFn: ({ signal }) => listMyFeedbackSubmissions(page, signal),
  })
}

export function useMyFeedbackSubmission(id: string | null) {
  const accountId = useAccountId()
  return useQuery({
    queryKey: [...feedbackKeys, accountId, "my-submission", id],
    queryFn: ({ signal }) => getMyFeedbackSubmission(id!, signal),
    enabled: Boolean(id),
  })
}

export function useQualitativeFeedback(
  filters: QualitativeFeedbackFilters,
  enabled = true
) {
  const accountId = useAccountId()
  return useQuery({
    queryKey: [...feedbackKeys, accountId, "qualitative", filters],
    queryFn: ({ signal }) => listQualitativeFeedback(filters, signal),
    enabled,
  })
}

export function useFeedbackSettings() {
  const accountId = useAccountId()
  return useQuery({
    queryKey: [...feedbackKeys, accountId, "settings"],
    queryFn: ({ signal }) => getFeedbackSettings(signal),
  })
}
