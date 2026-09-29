import { useMutation, useQueryClient } from "@tanstack/react-query"

import { logout } from "@/features/auth/api/auth-api"
import { userQueryKeys } from "@/features/users/query-keys"

export function useLogout() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: logout,
    onSettled: async () => {
      await queryClient.cancelQueries()
      queryClient.removeQueries({ queryKey: userQueryKeys.all })
    },
  })
}
