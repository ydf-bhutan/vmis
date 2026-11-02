"use client"
import { useQueryClient } from "@tanstack/react-query"
import { userQueryKeys } from "@/features/users/api/query-keys"
import { organizationOwnerKey } from "../api/owner-api"

export function useRefreshOwnOrganizations(ownerId: string) {
  const cache = useQueryClient()
  return () =>
    Promise.all([
      cache.invalidateQueries({ queryKey: organizationOwnerKey(ownerId) }),
      cache.invalidateQueries({ queryKey: userQueryKeys.all }),
      cache.invalidateQueries({ queryKey: ["onboarding"] }),
    ])
}
