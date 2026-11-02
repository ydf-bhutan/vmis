"use client"

import { useQuery, useQueryClient } from "@tanstack/react-query"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { userQueryKeys } from "@/features/users/api/query-keys"
import { getAccountSettings } from "../api/account-api"
import { ApiError } from "@/lib/api/http"

export function useAccountSettings() {
  const { data: user } = useCurrentUser()
  return useQuery({
    queryKey: [...userQueryKeys.all, "account", user?.id],
    queryFn: ({ signal }) => getAccountSettings(signal),
    enabled: Boolean(user?.id),
    retry: (count, error) =>
      count < 2 &&
      !(error instanceof ApiError && [401, 403, 404].includes(error.status)),
  })
}
export function useRefreshAccount() {
  const client = useQueryClient()
  return async () => {
    await Promise.all([
      client.invalidateQueries({ queryKey: userQueryKeys.all }),
      client.invalidateQueries({ queryKey: ["onboarding"] }),
    ])
  }
}
