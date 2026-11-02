"use client"
import {
  useMutation,
  useQuery,
  useQueryClient,
  type QueryFunction,
  type QueryKey,
} from "@tanstack/react-query"
import { toast } from "sonner"
import { ApiError } from "@/lib/api/http"
import { managementError } from "@/features/management/lib/workflow"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"

// Keep family prefixes for invalidation and isolate private records by account.
export function useManagementQuery<T>(options: {
  queryKey: QueryKey
  queryFn: QueryFunction<T>
  enabled?: boolean
  refetchInterval?: number
}) {
  const user = useCurrentUser()
  return useQuery({
    ...options,
    queryKey: [
      ...options.queryKey.slice(0, 2),
      user.data?.id ?? "anonymous",
      ...options.queryKey.slice(2),
    ],
    enabled: Boolean(user.data?.id) && options.enabled !== false,
    retry: (count, error) =>
      count < 2 &&
      !(
        error instanceof ApiError && [401, 403, 404, 409].includes(error.status)
      ),
  })
}

export function useManagementMutation<T, V>(
  mutationFn: (variables: V) => Promise<T>,
  affected: readonly QueryKey[]
) {
  const client = useQueryClient()
  async function refresh() {
    await Promise.all(
      affected.map((queryKey) => client.invalidateQueries({ queryKey }))
    )
  }
  return useMutation({
    mutationFn,
    onSuccess: async () => {
      await refresh()
      toast.success("Changes saved.")
    },
    onError: async (error) => {
      toast.error(managementError(error))
      if (error instanceof ApiError && [403, 404, 409].includes(error.status))
        await refresh()
    },
  })
}
