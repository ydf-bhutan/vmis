"use client"

import { useRef, useState } from "react"
import { useQueryClient } from "@tanstack/react-query"
import { login } from "@/features/auth/api/auth-api"
import { getCurrentUser } from "@/features/users/api/users-api"
import { userQueryKeys } from "@/features/users/api/query-keys"
import {
  registerAccount,
  registrationRequest,
  setRegistrationOwner,
} from "@/features/registration/api/registration-api"
import type {
  AccountInput,
  OnboardingStatus,
  PersonalProfile,
} from "@/features/registration/types/api"

export function useRegistrationAccount() {
  const [account, setAccount] = useState<{
    id: string
    email: string
    verified: boolean
  } | null>(null)
  const created = useRef<{ id: string; email: string } | null>(null)
  const queryClient = useQueryClient()
  async function authenticate(
    kind: "volunteer" | "applicant",
    mode: "new" | "existing",
    data: AccountInput,
    onAuthenticated?: () => void
  ) {
    if (account) {
      const status = await registrationRequest<OnboardingStatus>(
        "/me/onboarding-status"
      )
      if (kind === "volunteer" && !status.volunteer.volunteer_role)
        await registrationRequest("/me/volunteer-registration", "POST")
      const active = { ...account, verified: status.account.email_verified }
      setAccount(active)
      return {
        account: active,
        profile: await registrationRequest<PersonalProfile>("/me/profile"),
      }
    }
    const email = data.email.trim().toLowerCase()
    if (mode === "new" && !created.current) {
      const registered = await registerAccount(kind, { ...data, email })
      created.current = { id: registered.id, email }
    }
    if (created.current && created.current.email !== email)
      throw new Error(
        "Your account was created. Sign in using the same email address to continue."
      )
    await login({ email, password: data.password })
    queryClient.removeQueries({ queryKey: userQueryKeys.all })
    const user = await getCurrentUser()
    onAuthenticated?.()
    setRegistrationOwner(user.id)
    const active = { id: user.id, email: user.email, verified: false }
    setAccount(active)
    const status = await registrationRequest<OnboardingStatus>(
      "/me/onboarding-status"
    )
    active.verified = status.account.email_verified
    setAccount({ ...active })
    if (kind === "volunteer" && !status.volunteer.volunteer_role)
      await registrationRequest("/me/volunteer-registration", "POST")
    return {
      account: active,
      profile: await registrationRequest<PersonalProfile>("/me/profile"),
    }
  }
  return {
    account,
    authenticate,
    markVerified: () =>
      setAccount((current) =>
        current ? { ...current, verified: true } : current
      ),
  }
}
