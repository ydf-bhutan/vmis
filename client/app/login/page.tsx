import Image from "next/image"

import { PageTitle } from "@/components/page-title"
import { LoginForm } from "@/features/auth/components/login-form"
import { GuestGate } from "@/features/auth/components/guest-gate"
import { Header } from "@/components/header"
import { VerificationResumeGate } from "@/features/registration/components/verification-resume-gate"

export default function LoginPage() {
  return (
    <GuestGate followLoginReturn>
      <div className="flex min-h-svh flex-col bg-[#fffdfa] text-foreground">
        <Header />

        <main className="flex flex-1 justify-center px-5 pt-12 pb-16 sm:pt-16">
          <section
            aria-labelledby="login-heading"
            className="w-full max-w-sm"
          >
            <div className="mb-6 flex flex-col items-center text-center">
              <Image
                src="/logo-no-bg.png"
                alt="Y-VIA, Youth Development Fund"
                width={400}
                height={399}
                sizes="80px"
                className="size-20 object-contain"
                preload
              />
              <PageTitle id="login-heading" className="mt-3 text-foreground">
                Welcome to VMIS
              </PageTitle>
            </div>
            <VerificationResumeGate loginPage>
              <LoginForm />
            </VerificationResumeGate>
          </section>
        </main>
      </div>
    </GuestGate>
  )
}
