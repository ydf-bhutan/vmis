import { useQuery } from "@tanstack/react-query"

import { getCurrentUser } from "@/features/users/api/users-api"
import { userQueryKeys } from "@/features/users/query-keys"

export function useCurrentUser() {
  return useQuery({
    queryKey: userQueryKeys.current(),
    queryFn: getCurrentUser,
    enabled: typeof window !== "undefined",
  })
}
