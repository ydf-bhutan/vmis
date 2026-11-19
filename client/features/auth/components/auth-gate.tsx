"use client"

import { useEffect, type ReactNode } from "react"
import { useRouter } from "next/navigation"

import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { ApiError } from "@/lib/api/http"
import { attendanceReturnPath } from "@/features/events/lib/attendance-qr"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"

export function AuthGate({ children }: { children: ReactNode }) {
  const router = useRouter()
  const currentUser = useCurrentUser()
  const isUnauthorized =
    currentUser.error instanceof ApiError && currentUser.error.status === 401

  useEffect(() => {
    if (isUnauthorized) {
      const next = attendanceReturnPath(
        window.location.pathname + window.location.search
      )
      router.replace(
        next ? `/login?${new URLSearchParams({ next })}` : "/login"
      )
    }
  }, [isUnauthorized, router])

  if (currentUser.isPending || isUnauthorized) {
    return (
      <main
        role="status"
        className="grid min-h-svh place-items-center text-sm text-muted-foreground"
      >
        Checking your session...
      </main>
    )
  }

  if (currentUser.isError) {
    return (
      <main className="grid min-h-svh place-items-center p-6">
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
          >
            Try again
          </Button>
        </section>
      </main>
    )
  }

  return children
}
