"use client"

import { useEffect, useState, type ReactNode } from "react"
import { useRouter } from "next/navigation"
import { useQueryClient } from "@tanstack/react-query"
import { Button } from "@/components/ui/button"
import { LoginFormSkeleton } from "@/features/auth/components/login-form-skeleton"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { postLoginPath } from "@/features/auth/lib/login-return"
import {
  cancelVerification,
  refreshAccessToken,
  resumeVerification,
  type VerificationSession,
} from "@/features/auth/api/auth-api"
import { RegistrationFormSkeleton } from "./registration-form-skeleton"
import { EmailVerification } from "./email-verification"
import { registrationDestination } from "../data/registration-paths"

export function VerificationResumeGate({
  children,
  loginPage = false,
}: {
  children: ReactNode
  loginPage?: boolean
}) {
  const router = useRouter()
  const queryClient = useQueryClient()
  const [pending, setPending] = useState(true)
  const [session, setSession] = useState<VerificationSession | null>(null)
  const [error, setError] = useState("")
  const [attempt, setAttempt] = useState(0)
  useEffect(() => {
    let cancelled = false
    void resumeVerification()
      .then((result) => {
        if (!cancelled) setSession(result)
      })
      .catch((problem: unknown) => {
        if (!cancelled)
          setError(
            problem instanceof Error
              ? problem.message
              : "Unable to restore email verification."
          )
      })
      .finally(() => {
        if (!cancelled) setPending(false)
      })
    return () => {
      cancelled = true
    }
  }, [attempt])
  async function restart() {
    try {
      await cancelVerification()
      if (loginPage) {
        setSession(null)
        setError("")
      } else router.replace("/login")
    } catch (problem) {
      setError(
        problem instanceof Error
          ? problem.message
          : "Unable to restart verification."
      )
    }
  }
  if (pending)
    return loginPage ? <LoginFormSkeleton /> : <RegistrationFormSkeleton />
  if (error)
    return (
      <div className="space-y-4">
        <Alert variant="destructive" role="alert">
          <AlertDescription>{error}</AlertDescription>
        </Alert>
        <div className="flex flex-wrap gap-2">
          <Button
            variant="outline"
            onClick={() => {
              setError("")
              setPending(true)
              setAttempt((value) => value + 1)
            }}
          >
            Retry
          </Button>
          <Button variant="ghost" onClick={() => void restart()}>
            Log in again
          </Button>
        </div>
      </div>
    )
  if (session)
    return (
      <EmailVerification
        email={session.email}
        verificationToken={session.verification_token}
        initialChallenge={session.challenge}
        onVerified={async () => {
          await refreshAccessToken()
          await queryClient.cancelQueries()
          queryClient.removeQueries()
          router.replace(
            loginPage
              ? postLoginPath()
              : registrationDestination(session.registration_intent)
          )
        }}
      />
    )
  return children
}
