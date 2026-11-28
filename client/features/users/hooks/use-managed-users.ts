import { useQuery } from "@tanstack/react-query"
import { getManagedUsers, getManagedUser } from "@/features/users/api/users-api"
import { userQueryKeys } from "@/features/users/api/query-keys"

export function useManagedUsers() {
  return useQuery({
    queryKey: userQueryKeys.managed(),
    queryFn: () => getManagedUsers({ page: 1, pageSize: 100 }),
    enabled: typeof window !== "undefined",
  })
}

export function useManagedUser(userId: string) {
  return useQuery({
    queryKey: userQueryKeys.detail(userId),
    queryFn: () => getManagedUser(userId),
    enabled: typeof window !== "undefined" && Boolean(userId),
  })
}
