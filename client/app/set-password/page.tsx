import { SetPasswordForm } from "@/features/auth/components/set-password-form"
import { Skeleton } from "@/components/ui/skeleton"
import { AuthCardLayout } from "@/features/auth/components/auth-card-layout"
import { GuestGate } from "@/features/auth/components/guest-gate"

export const metadata = { referrer: "no-referrer" as const }

export default function SetPasswordPage() {
  return (
    <AuthCardLayout>
      <GuestGate
        pendingFallback={
          <Skeleton
            role="status"
            aria-label="Checking your session"
            className="h-44 w-full"
          />
        }
        clearTokenOnRedirect
        authenticatedDestination="/dashboard/settings/security"
        redirectMessage="You’re already signed in. To use an invitation or recovery link, sign out and reopen the email link."
      >
        <SetPasswordForm />
      </GuestGate>
    </AuthCardLayout>
  )
}
