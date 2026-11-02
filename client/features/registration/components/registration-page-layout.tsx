"use client"

import type { ReactNode } from "react"
import { usePathname } from "next/navigation"
import { HeartHandshake, MapPinned, UsersRound } from "lucide-react"
import { Footer } from "@/components/footer"
import { PageTitle } from "@/components/page-title"
import { RegistrationOptions } from "./registration-options"
import { VerificationResumeGate } from "./verification-resume-gate"
import { registrationOptionForPath } from "../data/registration-paths"

const pages = {
  volunteer: {
    title: "Volunteer registration",
    description:
      "Create your VMIS account and complete your participation details from your dashboard.",
    icon: HeartHandshake,
  },
  cluster: {
    title: "Cluster coordinator application",
    description:
      "Create your account and verify your email, then complete your Cluster coordinator application from your dashboard.",
    icon: UsersRound,
  },
  dzongkhag: {
    title: "Dzongkhag coordinator application",
    description:
      "Create your account and verify your email, then complete your Dzongkhag coordinator application from your dashboard.",
    icon: MapPinned,
  },
}

export function RegistrationPageLayout({ children }: { children: ReactNode }) {
  const kind = registrationOptionForPath(usePathname())
  const page = pages[kind]
  return (
    <>
      <main className="mx-auto w-full max-w-[680px] px-5 py-10 sm:px-7 sm:py-12">
        <RegistrationOptions active={kind}>
          <header>
            <PageTitle icon={page.icon}>{page.title}</PageTitle>
            <p className="mt-2 text-sm leading-6 text-muted-foreground">
              {page.description}
            </p>
          </header>
          <section aria-label={`${page.title} form`} className="mt-8">
            <VerificationResumeGate>{children}</VerificationResumeGate>
          </section>
        </RegistrationOptions>
      </main>
      <Footer />
    </>
  )
}
