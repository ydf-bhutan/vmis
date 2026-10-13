"use client"
import {
  useManagementQuery,
  useManagementMutation,
} from "@/features/management/hooks/use-management-mutation"
import {
  getQualifications,
  getQualification,
  saveQualification,
  setQualificationActive,
} from "../api/qualifications-api"

const affected = [["qualifications"], ["registration", "directory"], ["users"]]
export const useQualification = (id: string) =>
  useManagementQuery({
    queryKey: ["qualifications", "detail", id],
    queryFn: ({ signal }) => getQualification(id, signal),
    enabled: Boolean(id),
  })
export const useQualifications = (
  params: Parameters<typeof getQualifications>[0]
) =>
  useManagementQuery({
    queryKey: ["qualifications", "list", params],
    queryFn: ({ signal }) => getQualifications(params, signal),
  })
export const useSaveQualification = () =>
  useManagementMutation(saveQualification, affected)
export const useQualificationStatus = () =>
  useManagementMutation(setQualificationActive, affected)
