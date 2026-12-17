import { AccountRegistrationForm } from "@/features/registration/components/account-registration-form"
import { SignupGate } from "@/features/registration/components/signup-gate"
import { RegistrationFormSkeleton } from "@/features/registration/components/registration-form-skeleton"
import { GuestGate } from "@/features/auth/components/guest-gate"

export const metadata = {
  title: "Sign up | Y-VIA",
  robots: { index: false, follow: true },
}

export default async function RegistrationPage({
  searchParams,
}: {
  searchParams: Promise<{ application?: string | string[] }>
}) {
  const { application } = await searchParams
  const kind =
    application === "cluster" || application === "dzongkhag"
      ? application
      : undefined
  return (
    <GuestGate
      authenticatedDestination={
        kind ? `/dashboard/profile?application=${kind}` : "/dashboard/profile"
      }
      pendingFallback={<RegistrationFormSkeleton />}
    >
      <SignupGate kind={kind}>
        <AccountRegistrationForm kind={kind} />
      </SignupGate>
    </GuestGate>
  )
}
