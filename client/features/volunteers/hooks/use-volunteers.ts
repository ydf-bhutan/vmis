"use client"
import { useManagementQuery as useQuery } from "@/features/management/hooks/use-management-mutation"
import * as api from "../api/volunteers-api"
import type { ConsentMode } from "@/features/management/lib/workflow"
export const volunteerKeys = { all: ["management", "volunteers"] as const }
export const useVolunteers = (
  mode: ConsentMode,
  filters: Parameters<typeof api.getVolunteers>[1],
  enabled = true
) =>
  useQuery({
    queryKey: [...volunteerKeys.all, mode, "list", filters],
    queryFn: ({ signal }) => api.getVolunteers(mode, filters, signal),
    enabled,
  })
export const useVolunteer = (mode: ConsentMode, id: string) =>
  useQuery({
    queryKey: [...volunteerKeys.all, mode, "detail", id],
    queryFn: ({ signal }) => api.getVolunteer(mode, id, signal),
    enabled: Boolean(id),
  })
