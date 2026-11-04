"use client"

import { useQuery } from "@tanstack/react-query"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import {
  getFeedbackAnalytics,
  getFeedbackForm,
  getFeedbackSettings,
  getFeedbackSubmission,
  listFeedbackSubmissions,
  listQualitativeFeedback,
} from "./api"
import type { FeedbackFilters, QualitativeFeedbackFilters } from "./types"

export const feedbackKeys = ["overall-feedback"] as const

function useAccountId() {
  return useCurrentUser().data?.id ?? "anonymous"
}

export function useFeedbackForm() {
  const accountId = useAccountId()
  return useQuery({
    queryKey: [...feedbackKeys, accountId, "form"],
    queryFn: ({ signal }) => getFeedbackForm(signal),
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

export function useFeedbackAnalytics() {
  const accountId = useAccountId()
  return useQuery({
    queryKey: [...feedbackKeys, accountId, "analytics"],
    queryFn: ({ signal }) => getFeedbackAnalytics(signal),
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
