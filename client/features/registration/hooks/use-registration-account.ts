"use client"

import { useCallback, useRef, useState, useEffect } from "react"
import { useQueryClient } from "@tanstack/react-query"
import { login, type VerificationSession } from "@/features/auth/api/auth-api"
import { getCurrentUser } from "@/features/users/api/users-api"
import { getAccountSettings } from "@/features/account/api/account-api"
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
  const credentials = useRef<{ email: string; password: string } | null>(null)
  const [verification, setVerification] = useState<VerificationSession | null>(
    null
  )
  useEffect(
    () => () => {
      credentials.current = null
    },
    []
  )
  const queryClient = useQueryClient()
  const restore = useCallback(async () => {
    const user = await getCurrentUser()
    setRegistrationOwner(user.id)
    const details = await getAccountSettings()
    if (details.account.id !== user.id)
      throw new Error("Your account changed. Sign in again before continuing.")
    if (!details.profile)
      throw new Error(
        "Your profile is unavailable. Ask an administrator to check your profile access."
      )
    const active = {
      id: user.id,
      email: user.email,
      verified: Boolean(details.email_verified_at),
    }
    setAccount(active)
    return { account: active, profile: details.profile, details }
  }, [])
  async function register(
    kind: "volunteer" | "applicant",
    data: AccountInput,
    onAuthenticated?: () => void
  ) {
    if (account) {
      if (!account.verified) return { account, profile: null, details: null }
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
        details: await getAccountSettings(),
      }
    }
    const email = data.email.trim().toLowerCase()
    if (!created.current) {
      const registered = await registerAccount(kind, { ...data, email })
      created.current = { id: registered.id, email }
    }
    if (created.current && created.current.email !== email)
      throw new Error(
        "Your account was created. Sign in using the same email address to continue."
      )
    const loginResult = await login({ email, password: data.password })
    await queryClient.cancelQueries()
    queryClient.removeQueries()
    if (loginResult?.verificationRequired) {
      credentials.current = { email, password: data.password }
      setVerification(loginResult)
      const active = { id: loginResult.user_id, email, verified: false }
      setAccount(active)
      onAuthenticated?.()
      return { account: active, profile: null, details: null }
    }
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
      details: await getAccountSettings(),
    }
  }
  return {
    account,
    verificationToken: verification?.verification_token,
    restore,
    register,
    markVerified: async () => {
      if (credentials.current) {
        const result = await login(credentials.current)
        if (result?.verificationRequired)
          throw new Error("Verify your email before continuing.")
        credentials.current = null
        setVerification(null)
        await queryClient.cancelQueries()
        queryClient.removeQueries()
      }
      await restore()
    },
  }
}
