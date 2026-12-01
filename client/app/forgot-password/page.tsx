import type { Metadata } from "next"
import Link from "next/link"

import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { ForgotPasswordForm } from "@/features/auth/components/forgot-password-form"
import { GuestGate } from "@/features/auth/components/guest-gate"

export const metadata: Metadata = { title: "Recover your password | Y-VIA" }

export default function ForgotPasswordPage() {
  return (
    <GuestGate
      authenticatedDestination="/dashboard/settings/security"
      redirectMessage="You’re already signed in. You can change your password in account security."
    >
      <main className="mx-auto min-h-[60svh] w-full max-w-md space-y-5 px-5 py-12 sm:py-16">
        <PageTitle>Recover your password</PageTitle>
        <ForgotPasswordForm />
        <Button
          variant="outline"
          render={<Link href="/login" />}
          nativeButton={false}
        >
          Back to login
        </Button>
      </main>
    </GuestGate>
  )
}
