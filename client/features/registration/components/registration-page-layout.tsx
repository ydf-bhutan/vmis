import type { ReactNode } from "react"
import { UserRound } from "lucide-react"
import { PageTitle } from "@/components/page-title"
import { VerificationResumeGate } from "./verification-resume-gate"

export function RegistrationPageLayout({ children }: { children: ReactNode }) {
  return (
    <main className="mx-auto w-full max-w-sm px-5 pt-12 pb-16 sm:box-content sm:pt-16">
      <div>
        <PageTitle icon={UserRound}>Create your account</PageTitle>
      </div>
      <section aria-label="Sign up" className="mt-8">
        <VerificationResumeGate>{children}</VerificationResumeGate>
      </section>
    </main>
  )
}
