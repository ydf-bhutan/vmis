"use client"
import { useQueryClient } from "@tanstack/react-query"
import { useManagementQuery } from "@/features/management/hooks/use-management-mutation"
import { getRecord, ownCategories, getReviewPolicies } from "./api"

export const recordKeys = ["portfolio-records"] as const
export const useReviewPolicies = (admin = false) =>
  useManagementQuery({
    queryKey: [...recordKeys, admin ? "policy-settings" : "owner-policies"],
    queryFn: ({ signal }) => getReviewPolicies(admin, signal),
  })
export const useEvidenceRecord = (id: string, staff: boolean) =>
  useManagementQuery({
    queryKey: [...recordKeys, staff ? "staff" : "owner", id],
    queryFn: ({ signal }) => getRecord(id, staff, signal),
    enabled: Boolean(id),
  })
export const useAchievementCategories = (enabled = true) =>
  useManagementQuery({
    queryKey: [...recordKeys, "categories"],
    queryFn: ({ signal }) => ownCategories(signal),
    enabled,
  })
export function useRefreshEvidence() {
  const cache = useQueryClient()
  return () =>
    Promise.all([
      cache.invalidateQueries({ queryKey: recordKeys }),
      cache.invalidateQueries({ queryKey: ["portfolio"] }),
      cache.invalidateQueries({ queryKey: ["users"] }),
      cache.invalidateQueries({ queryKey: ["management", "volunteers"] }),
    ])
}
