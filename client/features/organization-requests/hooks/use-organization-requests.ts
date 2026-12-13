"use client"
import { useManagementQuery as useQuery } from "@/features/management/hooks/use-management-mutation"
import * as api from "../api/organization-requests-api"
import type { OrganizationRequestFilters } from "../types/organization-request"
import { useManagementMutation } from "@/features/management/hooks/use-management-mutation"
import { organizationKeys } from "@/features/organizations/hooks/use-organizations"
export const organizationRequestKeys = {
  all: ["management", "organization-requests"] as const,
}
export const useOrganizationRequests = (
  filters: OrganizationRequestFilters,
  enabled = true
) =>
  useQuery({
    queryKey: [...organizationRequestKeys.all, "list", filters],
    queryFn: ({ signal }) => api.getOrganizationRequests(filters, signal),
    enabled,
  })
export const useOrganizationRequest = (id: string) =>
  useQuery({
    queryKey: [...organizationRequestKeys.all, "detail", id],
    queryFn: ({ signal }) => api.getOrganizationRequest(id, signal),
    enabled: Boolean(id),
  })
export const useReviewOrganizationRequest = () =>
  useManagementMutation(api.reviewOrganizationRequest, [
    organizationRequestKeys.all,
    organizationKeys.all,
    ["management", "coordinator-applications"],
  ])
