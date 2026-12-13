"use client"

import { useEffect, useState, type ReactNode } from "react"
import { useRouter } from "next/navigation"
import { useQueryClient } from "@tanstack/react-query"
import { toast } from "sonner"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { postLoginPath } from "@/features/auth/lib/login-return"
import { getCurrentUser } from "@/features/users/api/users-api"
import { userQueryKeys } from "@/features/users/api/query-keys"
import { ApiError } from "@/lib/api/http"
import type { coordinatorApplicationPaths } from "@/features/registration/data/registration-paths"

type Admission =
  | { status: "checking" | "guest" | "redirecting" }
  | { status: "error"; message: string }

// Verify on entry, then retain admission until this page unmounts. Registration
// creates a full session only after email verification and then navigates to
// the dashboard itself; retain the form while that transition completes.
export function GuestGate({
  children,
  authenticatedDestination = "/dashboard",
  followLoginReturn = false,
  pendingFallback,
  redirectMessage = "You’re already signed in.",
  clearTokenOnRedirect = false,
}: {
  children: ReactNode
  authenticatedDestination?:
    | "/dashboard"
    | "/dashboard/settings/security"
    | "/dashboard/profile"
    | `/dashboard/profile?application=${keyof typeof coordinatorApplicationPaths}`
    | (typeof coordinatorApplicationPaths)[keyof typeof coordinatorApplicationPaths]
  pendingFallback?: ReactNode
  followLoginReturn?: boolean
  redirectMessage?: string
  clearTokenOnRedirect?: boolean
}) {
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
          queryFn: ({ signal }) => getCurrentUser(signal),
          staleTime: 0,
          retry: false,
        })
        if (cancelled) return
        if (!user?.id) throw new Error("The session response was invalid.")
        if (clearTokenOnRedirect) {
          const url = new URL(window.location.href)
          url.searchParams.delete("token")
          window.history.replaceState(
            null,
            "",
            url.pathname + url.search + url.hash
          )
        }
        setAdmission({ status: "redirecting" })
        toast.info(redirectMessage, { id: "already-signed-in" })
        router.replace(
          followLoginReturn ? postLoginPath() : authenticatedDestination
        )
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
  }, [
    attempt,
    clearTokenOnRedirect,
    authenticatedDestination,
    followLoginReturn,
    queryClient,
    redirectMessage,
    router,
  ])

  if (admission.status === "guest") return children

  if (admission.status === "error") {
    return (
      <div
        className={
          pendingFallback
            ? "grid min-h-44 place-items-center"
            : "grid min-h-svh place-items-center p-6"
        }
      >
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
      </div>
    )
  }

  if (pendingFallback && admission.status === "checking") return pendingFallback

  return (
    <div
      role="status"
      className={
        pendingFallback
          ? "grid min-h-44 place-items-center text-center text-sm text-muted-foreground"
          : "grid min-h-svh place-items-center text-sm text-muted-foreground"
      }
    >
      {admission.status === "redirecting"
        ? "You’re already signed in. Opening your account…"
        : "Checking your session…"}
    </div>
  )
}
