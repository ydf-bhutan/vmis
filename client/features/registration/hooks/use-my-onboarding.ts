"use client"

import { useQuery } from "@tanstack/react-query"
import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import type {
  Application,
  ApplicationSummary,
  OnboardingStatus,
} from "../types/api"
import type { SavedApplicationDraft } from "../types/coordinator-application"

export function useMyApplicationDrafts() {
  const { data: user } = useCurrentUser()
  return useQuery({
    queryKey: ["my-coordinator-drafts", user?.id],
    queryFn: async ({ signal }) =>
      (
        await authenticatedApiRequest<ApiResponse<SavedApplicationDraft[]>>(
          "/api/v1/me/coordinator-application-drafts",
          { signal }
        )
      ).data,
    enabled: Boolean(user?.id),
  })
}

export function useMyOnboarding(enabled = true) {
  const { data: user } = useCurrentUser()
  return useQuery({
    queryKey: ["onboarding", user?.id],
    queryFn: async ({ signal }) =>
      (
        await authenticatedApiRequest<ApiResponse<OnboardingStatus>>(
          "/api/v1/me/onboarding-status",
          { signal }
        )
      ).data,
    enabled: enabled && Boolean(user?.id),
  })
}

export function useMyApplications(
  page: number,
  filters: { status?: string; applicationType?: string } = {}
) {
  const { data: user } = useCurrentUser()
  const params = new URLSearchParams({ page: String(page), page_size: "20" })
  if (filters.status) params.set("status", filters.status)
  if (filters.applicationType)
    params.set("application_type", filters.applicationType)
  return useQuery({
    queryKey: [
      "my-coordinator-applications",
      user?.id,
      page,
      filters.status,
      filters.applicationType,
    ],
    queryFn: ({ signal }) =>
      authenticatedApiRequest<PaginatedApiResponse<ApplicationSummary>>(
        `/api/v1/me/coordinator-applications?${params}`,
        { signal }
      ),
    enabled: Boolean(user?.id),
  })
}

export function myApplicationKey(
  userId: string | undefined,
  applicationId: string
) {
  return ["my-coordinator-application", userId, applicationId] as const
}

export function useMyApplication(applicationId: string) {
  const { data: user } = useCurrentUser()
  return useQuery({
    queryKey: myApplicationKey(user?.id, applicationId),
    queryFn: async ({ signal }) =>
      (
        await authenticatedApiRequest<ApiResponse<Application>>(
          `/api/v1/me/coordinator-applications/${encodeURIComponent(applicationId)}`,
          { signal }
        )
      ).data,
    enabled: Boolean(user?.id),
  })
}
