"use client"
import { useQuery } from "@tanstack/react-query"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { userQueryKeys } from "@/features/users/api/query-keys"
import { getMyPortfolio, getStaffPortfolio } from "./api"
export function usePortfolio(target?: {
  kind: "volunteers" | "coordinators"
  userId: string
}) {
  const { data: user } = useCurrentUser()
  return useQuery({
    queryKey: [
      ...userQueryKeys.all,
      "portfolio",
      user?.id,
      target?.kind ?? "me",
      target?.userId ?? user?.id,
    ],
    queryFn: ({ signal }) =>
      target
        ? getStaffPortfolio(target.kind, target.userId, signal)
        : getMyPortfolio(signal),
    enabled: Boolean(user?.id),
    refetchOnWindowFocus: target ? true : "always",
    retry: false,
  })
}
