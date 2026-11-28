import type { ReactNode } from "react"
import { UserRound } from "lucide-react"
import { Footer } from "@/components/footer"
import { PageTitle } from "@/components/page-title"
import { VerificationResumeGate } from "./verification-resume-gate"

export function RegistrationPageLayout({ children }: { children: ReactNode }) {
  return (
    <>
      <main className="mx-auto w-full max-w-[680px] px-5 py-10 sm:px-7 sm:py-12">
        <PageTitle icon={UserRound}>Create your account</PageTitle>
        <section aria-label="Sign up" className="mt-8">
          <VerificationResumeGate>{children}</VerificationResumeGate>
        </section>
      </main>
      <Footer />
    </>
  )
}
