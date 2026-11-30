import type { Metadata } from "next"
import Link from "next/link"

import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"

export const metadata: Metadata = { title: "Recover your password | Y-VIA" }

export default function ForgotPasswordPage() {
  return (
    <main className="mx-auto min-h-[60svh] w-full max-w-md space-y-5 px-5 py-12 sm:py-16">
      <PageTitle>Recover your password</PageTitle>
      <p className="text-sm leading-7 text-muted-foreground sm:text-base">
        Ask your VMIS administrator to send a password recovery link to the
        email address on your account.
      </p>
      <Button
        variant="outline"
        render={<Link href="/login" />}
        nativeButton={false}
      >
        Back to login
      </Button>
    </main>
  )
}
