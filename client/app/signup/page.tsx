import { AccountRegistrationForm } from "@/features/registration/components/account-registration-form"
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
      <AccountRegistrationForm kind={kind} />
    </GuestGate>
  )
}
