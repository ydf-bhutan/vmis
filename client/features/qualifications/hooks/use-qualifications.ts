"use client"
import {
  useManagementQuery,
  useManagementMutation,
} from "@/features/management/hooks/use-management-mutation"
import {
  getQualifications,
  saveQualification,
  setQualificationActive,
} from "../api/qualifications-api"

const affected = [["qualifications"], ["registration", "directory"], ["users"]]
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
