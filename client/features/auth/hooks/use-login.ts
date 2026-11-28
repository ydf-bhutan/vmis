import { useMutation, useQueryClient } from "@tanstack/react-query"

import { login } from "@/features/auth/api/auth-api"
import { authQueryKeys } from "@/features/auth/api/query-keys"
import type { LoginCredentials } from "@/features/auth/types/auth"
import type { RegistrationOption } from "@/features/registration/data/registration-paths"
import type { GetTurnstileToken } from "@/features/auth/components/turnstile"

export function useLogin(getTurnstileToken?: GetTurnstileToken) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationKey: authQueryKeys.login(),
    mutationFn: ({
      registrationIntent,
      ...credentials
    }: LoginCredentials & { registrationIntent?: RegistrationOption }) =>
      login(credentials, registrationIntent, getTurnstileToken),
    onSuccess: async () => {
      await queryClient.cancelQueries()
      queryClient.removeQueries()
    },
  })
}
