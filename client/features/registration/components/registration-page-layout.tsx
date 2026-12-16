import type { ReactNode } from "react"
import { AuthCardLayout } from "@/features/auth/components/auth-card-layout"
import { VerificationResumeGate } from "./verification-resume-gate"

export function RegistrationPageLayout({ children }: { children: ReactNode }) {
  return (
    <AuthCardLayout
      title="Create your account"
      description="Join Y-VIA to find volunteering opportunities and build your digital portfolio."
    >
      <section aria-label="Sign up">
        <VerificationResumeGate>{children}</VerificationResumeGate>
      </section>
    </AuthCardLayout>
  )
}
