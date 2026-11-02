import type { Metadata } from "next"
import { AccountRegistrationForm } from "@/features/registration/components/account-registration-form"
import { RegistrationFormSkeleton } from "@/features/registration/components/registration-form-skeleton"
import { GuestGate } from "@/features/auth/components/guest-gate"

export const metadata: Metadata = {
  title: "Volunteer registration | Y-VIA",
  description:
    "Create your VMIS account to volunteer with Young Volunteers in Action.",
  robots: { index: false, follow: true },
}

export default function VolunteerRegistrationPage() {
  return (
    <GuestGate
      authenticatedDestination="/dashboard/profile"
      pendingFallback={<RegistrationFormSkeleton />}
    >
      <AccountRegistrationForm />
    </GuestGate>
  )
}
