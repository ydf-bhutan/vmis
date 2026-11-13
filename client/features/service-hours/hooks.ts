"use client"

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import {
  acknowledgeBadgeCelebration,
  getMyServiceHours,
  serviceHourKeys,
} from "./api"

export function useMyServiceHours(enabled = true) {
  const user = useCurrentUser()
  return useQuery({
    queryKey: serviceHourKeys.my(user.data?.id ?? "signed-out"),
    queryFn: ({ signal }) => getMyServiceHours(signal),
    enabled:
      enabled &&
      Boolean(user.data?.id) &&
      Boolean(user.data?.permissions.includes("hours.read")),
  })
}

export function useAcknowledgeBadgeCelebration() {
  const user = useCurrentUser()
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: acknowledgeBadgeCelebration,
    onSuccess: () =>
      queryClient.invalidateQueries({
        queryKey: serviceHourKeys.my(user.data?.id ?? "signed-out"),
      }),
  })
}
