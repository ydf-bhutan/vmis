"use client"
import { useManagementQuery as useQuery } from "@/features/management/hooks/use-management-mutation"
import * as api from "../api/organizations-api"
import type { OrganizationFilters } from "../types/organization"
import { useManagementMutation } from "@/features/management/hooks/use-management-mutation"
export const organizationKeys = {
  all: ["management", "organizations"] as const,
}
export const useOrganizations = (filters: OrganizationFilters) =>
  useQuery({
    queryKey: [...organizationKeys.all, "list", filters],
    queryFn: ({ signal }) => api.getOrganizations(filters, signal),
  })
export const useOrganization = (id: string) =>
  useQuery({
    queryKey: [...organizationKeys.all, "detail", id],
    queryFn: ({ signal }) => api.getOrganization(id, signal),
    enabled: Boolean(id),
  })
export const useSaveOrganization = () =>
  useManagementMutation(api.saveOrganization, [
    organizationKeys.all,
    ["registration", "organizations"],
  ])
export const useOrganizationStatus = () =>
  useManagementMutation(api.changeOrganizationStatus, [
    organizationKeys.all,
    ["registration", "organizations"],
  ])
