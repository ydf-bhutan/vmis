import { useMutation, useQueryClient } from "@tanstack/react-query"

import { login } from "@/features/auth/api/auth-api"
import { authQueryKeys } from "@/features/auth/api/query-keys"
import type { LoginCredentials } from "@/features/auth/types/auth"
import type { RegistrationOption } from "@/features/registration/data/registration-paths"

export function useLogin() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationKey: authQueryKeys.login(),
    mutationFn: ({
      registrationIntent,
      ...credentials
    }: LoginCredentials & { registrationIntent?: RegistrationOption }) =>
      login(credentials, registrationIntent),
    onSuccess: async () => {
      await queryClient.cancelQueries()
      queryClient.removeQueries()
    },
  })
}
