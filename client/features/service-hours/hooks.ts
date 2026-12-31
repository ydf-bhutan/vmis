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
    refetchInterval: (query) =>
      query.state.data?.badges.some(
        (badge) => badge.certificate_status === "ISSUING"
      )
        ? 30_000
        : false,
    enabled:
      enabled &&
      Boolean(user.data?.id) &&
      Boolean(user.data?.permissions.includes("hours.read")),
  })
}

/**
 * Whether to show service hours and badges at all. Administrators who cannot
 * earn them still see what they earned before taking the role.
 */
export function useShowsServiceProgress() {
  const user = useCurrentUser().data
  const { data } = useMyServiceHours()
  if (!user?.permissions.includes("hours.read")) return false
  // The signed-in user carries the answer, so the link appears with the rest of
  // the menu instead of after the much larger hours request.
  const earns =
    user.earns_service_hours ??
    data?.can_earn ??
    !user.role_codes?.includes("ADMIN")
  if (earns) return true
  if (!data) return false
  return (
    Number(data.combined_hours ?? data.verified_hours) > 0 ||
    Number(data.pending_hours) > 0 ||
    data.badges.length > 0
  )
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
