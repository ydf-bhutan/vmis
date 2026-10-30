import { useMutation, useQueryClient } from "@tanstack/react-query"

import { logout } from "@/features/auth/api/auth-api"

export function useLogout() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: logout,
    onSettled: async () => {
      await queryClient.cancelQueries()
      queryClient.removeQueries()
    },
  })
}
