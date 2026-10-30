import Link from "next/link"
import { ArrowLeft, HeartHandshake } from "lucide-react"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { VolunteerRegistrationForm } from "../components/volunteer-registration-form"

export function ParticipationSetupPage() {
  return (
    <main className="mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-10">
      <Button
        variant="outline"
        nativeButton={false}
        role="link"
        render={<Link href="/dashboard" />}
      >
        <ArrowLeft className="size-4" />
        Back
      </Button>
      <div className="mt-6">
        <PageTitle icon={HeartHandshake}>Participation details</PageTitle>
        <p className="mt-1 text-sm text-muted-foreground">
          Continue with your saved profile and complete any missing
          participation requirements. Your coordinator appointment is managed
          separately.
        </p>
      </div>
      <div className="mt-8">
        <VolunteerRegistrationForm />
      </div>
    </main>
  )
}
