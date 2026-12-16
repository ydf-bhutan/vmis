import { LoginForm } from "@/features/auth/components/login-form"
import { LoginFormSkeleton } from "@/features/auth/components/login-form-skeleton"
import { GuestGate } from "@/features/auth/components/guest-gate"
import { AuthCardLayout } from "@/features/auth/components/auth-card-layout"
import { VerificationResumeGate } from "@/features/registration/components/verification-resume-gate"

export default function LoginPage() {
  return (
    <AuthCardLayout
      title="Welcome to VMIS"
      description="Sign in to track your service, events and portfolio."
    >
      <section aria-label="Log in">
        <GuestGate followLoginReturn pendingFallback={<LoginFormSkeleton />}>
          <VerificationResumeGate loginPage>
            <LoginForm />
          </VerificationResumeGate>
        </GuestGate>
      </section>
    </AuthCardLayout>
  )
}
