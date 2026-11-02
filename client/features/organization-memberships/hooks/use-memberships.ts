"use client"
import { useManagementQuery as useQuery } from "@/features/management/hooks/use-management-mutation"
import * as api from "../api/memberships-api"
import { useManagementMutation } from "@/features/management/hooks/use-management-mutation"
export const membershipKeys = { all: ["management", "memberships"] as const }
export const useMemberships = (
  filters: Parameters<typeof api.getMemberships>[0],
  enabled = true
) =>
  useQuery({
    queryKey: [...membershipKeys.all, "list", filters],
    queryFn: ({ signal }) => api.getMemberships(filters, signal),
    enabled,
  })
export const useReviewMembership = () =>
  useManagementMutation(api.reviewMembership, [
    membershipKeys.all,
    ["my-organizations"],
    ["users"],
    ["onboarding"],
    ["management", "volunteers"],
    ["management", "volunteer-consents"],
  ])

export const useMembershipReview = (id: string) =>
  useQuery({
    queryKey: [...membershipKeys.all, "detail", id],
    queryFn: ({ signal }) => api.getMembershipReview(id, signal),
    enabled: Boolean(id),
    refetchInterval: 30_000,
  })
