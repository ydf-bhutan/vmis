"use client"

import { useState, type ReactNode } from "react"
import Link from "next/link"
import { UserRoundX } from "lucide-react"
import { EmptyState } from "@/components/empty-state"
import { Button } from "@/components/ui/button"
import { useRegistrationOptions } from "../hooks/use-registration-options"
import type { CoordinatorKind } from "../types/coordinator-application"
import { RegistrationFormSkeleton } from "./registration-form-skeleton"

/** Presentation only: the server refuses registration while sign-ups are closed. */
export function SignupGate({
  kind,
  children,
}: {
  kind?: CoordinatorKind
  children: ReactNode
}) {
  const options = useRegistrationOptions()
  // Once shown, keep the form: registering clears the query cache, and someone
  // entering their email code must not lose the page if the setting changes.
  const [admitted, setAdmitted] = useState(false)
  if (
    !admitted &&
    (options.failureCount > 0 ||
      options.isError ||
      (options.data && options.data.allow_public_registration !== false))
  )
    setAdmitted(true)

  if (admitted) return children
  if (!options.data) return <RegistrationFormSkeleton />
  return (
    <EmptyState
      icon={UserRoundX}
      title="Sign-ups are closed"
      description="We’re not accepting new accounts right now. If you already have an account or an invitation, you can still use it."
      action={
        <Button
          nativeButton={false}
          render={
            <Link href={kind ? `/login?application=${kind}` : "/login"} />
          }
        >
          Log in
        </Button>
      }
    />
  )
}
