"use client"
import type { PaginationParams } from "@/lib/api/types"
import { useManagementQuery as useQuery } from "@/features/management/hooks/use-management-mutation"
import * as api from "../api/coordinators-api"
import type {
  ApplicationFilters,
  CoordinatorFilters,
} from "../types/coordinator"
import { useManagementMutation } from "@/features/management/hooks/use-management-mutation"
export const applicationKeys = {
  all: ["management", "coordinator-applications"] as const,
}
export const coordinatorKeys = { all: ["management", "coordinators"] as const }
const scopeKeys = [
  ["management", "volunteer-consents"],
  ["management", "volunteers"],
  ["management", "memberships"],
] as const
export const useApplications = (filters: ApplicationFilters, enabled = true) =>
  useQuery({
    queryKey: [...applicationKeys.all, "list", filters],
    queryFn: ({ signal }) => api.getApplications(filters, signal),
    enabled,
  })
export const useApplication = (id: string) =>
  useQuery({
    queryKey: [...applicationKeys.all, "detail", id],
    queryFn: ({ signal }) => api.getApplication(id, signal),
    enabled: Boolean(id),
  })
const reviewKeys = [applicationKeys.all, coordinatorKeys.all, ...scopeKeys]
export const useReviewApplication = () =>
  useManagementMutation(api.reviewApplication, reviewKeys)
export const useReviewPseaCertificate = () =>
  useManagementMutation(api.reviewPseaCertificate, reviewKeys)
export const useCoordinators = (filters: CoordinatorFilters) =>
  useQuery({
    queryKey: [...coordinatorKeys.all, "list", filters],
    queryFn: ({ signal }) => api.getCoordinators(filters, signal),
  })
export const useScopedClusterCoordinators = (
  filters: PaginationParams & { search: string }
) =>
  useQuery({
    queryKey: [...coordinatorKeys.all, "scoped", filters],
    queryFn: ({ signal }) => api.getScopedClusterCoordinators(filters, signal),
  })
export const useCoordinator = (id: string) =>
  useQuery({
    queryKey: [...coordinatorKeys.all, "detail", id],
    queryFn: ({ signal }) => api.getCoordinator(id, signal),
    enabled: Boolean(id),
  })
export const useOrganizationAssignments = (id: string, page: number) =>
  useQuery({
    queryKey: [...coordinatorKeys.all, "organization", id, page],
    queryFn: ({ signal }) =>
      api.getOrganizationAssignments(id, { page, page_size: 10 }, signal),
    enabled: Boolean(id),
  })
export const useEndAssignment = () =>
  useManagementMutation(api.endAssignment, [coordinatorKeys.all, ...scopeKeys])
export const useAssignCoordinator = () =>
  useManagementMutation(api.assignCoordinator, [
    coordinatorKeys.all,
    ...scopeKeys,
  ])

export const useReplaceAssignment = () =>
  useManagementMutation(api.replaceAssignment, [
    coordinatorKeys.all,
    ...scopeKeys,
  ])
