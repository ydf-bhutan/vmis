"use client"

import { useEffect, useState, type ReactNode } from "react"
import { useRouter } from "next/navigation"
import { useQueryClient } from "@tanstack/react-query"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { getCurrentUser } from "@/features/users/api/users-api"
import { userQueryKeys } from "@/features/users/api/query-keys"
import { ApiError } from "@/lib/api/http"

type Admission =
  | { status: "checking" | "guest" | "redirecting" }
  | { status: "error"; message: string }

// Verify on entry, then retain admission until this page unmounts. Registration
// creates a session before email verification, document uploads, and onboarding
// finish; reacting to that new session would interrupt the active flow.
export function GuestGate({ children }: { children: ReactNode }) {
  const router = useRouter()
  const queryClient = useQueryClient()
  const [attempt, setAttempt] = useState(0)
  const [admission, setAdmission] = useState<Admission>({ status: "checking" })

  useEffect(() => {
    let cancelled = false
    async function verifySession() {
      try {
        const user = await queryClient.fetchQuery({
          queryKey: userQueryKeys.current(),
          queryFn: getCurrentUser,
          staleTime: 0,
          retry: false,
        })
        if (cancelled) return
        if (!user?.id) throw new Error("The session response was invalid.")
        setAdmission({ status: "redirecting" })
        router.replace("/dashboard")
      } catch (error) {
        if (cancelled) return
        if (error instanceof ApiError && error.status === 401) {
          setAdmission({ status: "guest" })
        } else {
          setAdmission({
            status: "error",
            message:
              error instanceof Error ? error.message : "Please try again.",
          })
        }
      }
    }
    void verifySession()
    return () => {
      cancelled = true
    }
  }, [attempt, queryClient, router])

  if (admission.status === "guest") return children

  if (admission.status === "error") {
    return (
      <main className="grid min-h-svh place-items-center p-6">
        <section
          aria-labelledby="guest-session-error"
          className="max-w-sm text-center"
        >
          <PageTitle id="guest-session-error">
            We couldn&apos;t verify your session
          </PageTitle>
          <p role="alert" className="mt-2 text-sm text-muted-foreground">
            {admission.message}
          </p>
          <Button
            className="mt-5"
            onClick={() => {
              setAdmission({ status: "checking" })
              setAttempt((current) => current + 1)
            }}
          >
            Try again
          </Button>
        </section>
      </main>
    )
  }

  return (
    <main
      role="status"
      className="grid min-h-svh place-items-center text-sm text-muted-foreground"
    >
      {admission.status === "redirecting"
        ? "Opening your dashboard…"
        : "Checking your session…"}
    </main>
  )
}
