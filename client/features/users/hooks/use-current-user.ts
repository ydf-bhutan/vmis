import { useQuery } from "@tanstack/react-query"

import { getCurrentUser } from "@/features/users/api/users-api"
import { userQueryKeys } from "@/features/users/api/query-keys"

export function useCurrentUser() {
  return useQuery({
    queryKey: userQueryKeys.current(),
    queryFn: getCurrentUser,
    refetchOnWindowFocus: "always",
    enabled: typeof window !== "undefined",
  })
}
