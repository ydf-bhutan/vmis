import { useMutation, useQueryClient } from "@tanstack/react-query"

import { login } from "@/features/auth/api/auth-api"
import { authQueryKeys } from "@/features/auth/query-keys"
import type { LoginCredentials } from "@/features/auth/types/auth"
import { userQueryKeys } from "@/features/users/query-keys"

export function useLogin() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationKey: authQueryKeys.login(),
    mutationFn: (credentials: LoginCredentials) => login(credentials),
    onSuccess: () => {
      queryClient.removeQueries({ queryKey: userQueryKeys.all })
    },
  })
}
