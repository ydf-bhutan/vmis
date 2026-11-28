"use client"

import { useEffect } from "react"
import { useQuery, useQueryClient } from "@tanstack/react-query"
import { toast } from "sonner"
import {
  getOrganizationTypes,
  ORGANIZATION_TYPES_CHANGED_EVENT,
} from "@/features/organization-types/api/organization-types-api"

export function useOrganizationTypesQuery() {
  const queryClient = useQueryClient()
  const query = useQuery({
    queryKey: ["organization-types"],
    queryFn: getOrganizationTypes,
  })
  useEffect(() => {
    const changed = () => {
      void queryClient.invalidateQueries({ queryKey: ["organization-types"] })
    }
    window.addEventListener(ORGANIZATION_TYPES_CHANGED_EVENT, changed)
    return () =>
      window.removeEventListener(ORGANIZATION_TYPES_CHANGED_EVENT, changed)
  }, [queryClient])
  useEffect(() => {
    if (query.error)
      toast.error(
        query.error instanceof Error
          ? query.error.message
          : "Could not load organization / institution types."
      )
  }, [query.error])
  return query
}

export function useOrganizationTypes() {
  const query = useOrganizationTypesQuery()
  return query.data ?? (query.isPending ? null : [])
}
