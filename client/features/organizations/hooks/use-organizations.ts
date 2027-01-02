"use client"
import { useManagementQuery as useQuery } from "@/features/management/hooks/use-management-mutation"
import * as api from "../api/organizations-api"
import type { OrganizationFilters } from "../types/organization"
import { useManagementMutation } from "@/features/management/hooks/use-management-mutation"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { toast } from "sonner"
import { ApiError } from "@/lib/api/http"
import { managementError } from "@/features/management/lib/workflow"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
export const organizationKeys = {
  all: ["management", "organizations"] as const,
}
export const useOrganizations = (
  filters: OrganizationFilters,
  enabled = true
) =>
  useQuery({
    queryKey: [...organizationKeys.all, "list", filters],
    enabled,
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
export function useDeleteOrganization(onDeleted: () => void) {
  const client = useQueryClient()
  const user = useCurrentUser()
  return useMutation({
    mutationFn: api.deleteOrganization,
    onSuccess: async (_, id) => {
      client.setQueryData(
        [...organizationKeys.all, user.data?.id ?? "anonymous", "detail", id],
        null
      )
      onDeleted()
      await Promise.all([
        client.invalidateQueries({
          queryKey: organizationKeys.all,
          predicate: ({ queryKey }) =>
            queryKey[3] === "list" || queryKey[2] === "status-counts",
        }),
        client.invalidateQueries({
          queryKey: ["registration", "organizations"],
        }),
      ])
      toast.success("Organization / Institution deleted.")
    },
    onError: async (error) => {
      toast.error(managementError(error))
      if (error instanceof ApiError && [403, 404, 409].includes(error.status)) {
        await client.invalidateQueries({ queryKey: organizationKeys.all })
      }
    },
  })
}
