import type { Metadata } from "next"
import Link from "next/link"

import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { AuthCardLayout } from "@/features/auth/components/auth-card-layout"
import { ForgotPasswordForm } from "@/features/auth/components/forgot-password-form"
import { GuestGate } from "@/features/auth/components/guest-gate"

export const metadata: Metadata = { title: "Recover your password | Y-VIA" }

export default function ForgotPasswordPage() {
  return (
    <AuthCardLayout title="Recover your password">
      <GuestGate
        pendingFallback={
          <Skeleton
            role="status"
            aria-label="Checking your session"
            className="h-44 w-full"
          />
        }
        authenticatedDestination="/dashboard/settings/security"
        redirectMessage="You’re already signed in. You can change your password in account security."
      >
        <section aria-label="Recover your password" className="space-y-5">
          <ForgotPasswordForm />
          <Button
            variant="outline"
            render={<Link href="/login" />}
            nativeButton={false}
          >
            Back to login
          </Button>
        </section>
      </GuestGate>
    </AuthCardLayout>
  )
}
