import Image from "next/image"

import { PageTitle } from "@/components/page-title"
import { LoginForm } from "@/features/auth/components/login-form"
import { GuestGate } from "@/features/auth/components/guest-gate"
import { Header } from "@/components/header"
import { VerificationResumeGate } from "@/features/registration/components/verification-resume-gate"
import roundedHills from "@/assets/abstract-rounded-hills.webp"

export default function LoginPage() {
  return (
    <GuestGate followLoginReturn>
      <div className="relative isolate flex min-h-svh flex-col overflow-clip bg-background text-foreground">
        <Image
          src={roundedHills}
          alt=""
          fill
          preload
          sizes="100vw"
          className="pointer-events-none absolute inset-0 -z-10 object-cover object-center opacity-50"
        />

        <Header />

        <main className="relative z-10 flex flex-1 justify-center px-5 pt-20 pb-16 sm:pt-24">
          <section
            aria-labelledby="login-heading"
            className="w-full max-w-[304px]"
          >
            <div className="mb-6 flex flex-col items-center text-center">
              <Image
                src="/logo-no-bg.png"
                alt="Y-VIA, Youth Development Fund"
                width={400}
                height={399}
                sizes="104px"
                className="size-[104px] object-contain"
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
