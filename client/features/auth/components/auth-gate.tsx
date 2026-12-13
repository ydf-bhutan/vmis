"use client"

import { useEffect, type ReactNode } from "react"
import { useRouter } from "next/navigation"

import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { ApiError, isTransientApiError } from "@/lib/api/http"
import { loginReturnPath } from "@/features/auth/lib/login-return"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"

export function AuthGate({
  children,
  pendingFallback,
}: {
  children: ReactNode
  pendingFallback?: ReactNode
}) {
  const router = useRouter()
  const currentUser = useCurrentUser()
  const isUnauthorized =
    currentUser.error instanceof ApiError && currentUser.error.status === 401

  useEffect(() => {
    if (isUnauthorized) {
      const next = loginReturnPath(
        window.location.pathname + window.location.search
      )
      router.replace(
        next ? `/login?${new URLSearchParams({ next })}` : "/login"
      )
    }
  }, [isUnauthorized, router])

  if (currentUser.isPending || isUnauthorized) {
    return (
      pendingFallback ?? (
        <main
          role="status"
          className="grid min-h-svh place-items-center text-sm text-muted-foreground"
        >
          Checking your session...
        </main>
      )
    )
  }

  if (
    currentUser.isError &&
    (!currentUser.data || !isTransientApiError(currentUser.error))
  ) {
    return (
      <main className="grid min-h-64 place-items-center p-6">
        <section
          aria-labelledby="session-error-heading"
          className="max-w-sm text-center"
        >
          <PageTitle id="session-error-heading">
            We couldn&apos;t verify your session
          </PageTitle>
          <p role="alert" className="mt-2 text-sm text-muted-foreground">
            {currentUser.error.message}
          </p>
          <Button
            type="button"
            className="mt-5"
            onClick={() => void currentUser.refetch()}
            disabled={currentUser.isFetching}
          >
            Try again
          </Button>
        </section>
      </main>
    )
  }

  return children
}
