import { SetPasswordForm } from "@/features/auth/components/set-password-form"
import { GuestGate } from "@/features/auth/components/guest-gate"

export const metadata = { referrer: "no-referrer" as const }

export default function SetPasswordPage() {
  return (
    <GuestGate
      clearTokenOnRedirect
      authenticatedDestination="/dashboard/settings/security"
      redirectMessage="You’re already signed in. To use an invitation or recovery link, sign out and reopen the email link."
    >
      <main className="mx-auto flex min-h-[70svh] w-full max-w-md items-center px-5 py-12">
        <SetPasswordForm />
      </main>
    </GuestGate>
  )
}
