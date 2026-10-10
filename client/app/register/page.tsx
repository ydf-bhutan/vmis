import type { Metadata } from "next"
import { Footer } from "@/components/footer"
import { InnerPageHero } from "@/components/inner-page-hero"
import { VolunteerRegistrationForm } from "@/features/registration/components/volunteer-registration-form"
import { GuestGate } from "@/features/auth/components/guest-gate"

export const metadata: Metadata = {
  title: "Volunteer registration | Y-VIA",
  description:
    "Find your place in Young Volunteers in Action. Join young people across Bhutan in serving your community.",
  robots: { index: false, follow: true },
}

export default function RegisterPage() {
  return (
    <GuestGate>
      <main>
        <InnerPageHero
          id="registration-title"
          eyebrow="Volunteer registration"
          title="A place to serve."
          accent="A chance to grow."
          description="Join young people across Bhutan in putting care for your community into action."
          className="pb-10 sm:pb-12 [&_h1]:text-3xl sm:[&_h1]:text-4xl [&_span.text-primary-text]:text-inherit"
        />
        <section
          aria-label="Volunteer registration form"
          className="min-h-[680px] bg-card px-5 py-12 text-card-foreground sm:py-16"
        >
          <VolunteerRegistrationForm />
        </section>
      </main>
      <Footer />
    </GuestGate>
  )
}
