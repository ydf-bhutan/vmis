"use client"
import { useManagementQuery as useQuery } from "@/features/management/hooks/use-management-mutation"
import * as api from "../api/volunteer-consents-api"
import type { ConsentFilters } from "../types/volunteer-consent"
import type { ConsentMode } from "@/features/management/lib/workflow"
import { useManagementMutation } from "@/features/management/hooks/use-management-mutation"
export const consentKeys = {
  all: ["management", "volunteer-consents"] as const,
}
export const useConsents = (
  mode: ConsentMode,
  filters: ConsentFilters,
  enabled = true
) =>
  useQuery({
    queryKey: [...consentKeys.all, mode, "list", filters],
    queryFn: ({ signal }) => api.getConsents(mode, filters, signal),
    enabled,
  })
export const useConsent = (mode: ConsentMode, id: string) =>
  useQuery({
    queryKey: [...consentKeys.all, mode, "detail", id],
    queryFn: ({ signal }) => api.getConsent(mode, id, signal),
    enabled: Boolean(id),
    refetchInterval: 30_000,
  })
export const useReviewConsent = () =>
  useManagementMutation(api.reviewConsent, [
    consentKeys.all,
    ["management", "memberships"],
    ["users"],
    ["owner-consent"],
    ["my-organizations"],
    ["management", "volunteers"],
    ["onboarding"],
  ])
