"use client"

import Link from "next/link"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { useMyOnboarding } from "../hooks/use-my-onboarding"

export function ParticipationNotice() {
  const query = useMyOnboarding()
  if (!query.data || query.data.volunteer.eligible_for_participation)
    return null
  return (
    <Alert className="mb-5">
      <AlertTitle>Participation requirements need attention</AlertTitle>
      <AlertDescription>
        Complete any missing details or check outstanding reviews before
        registering. Your coordinator appointment does not bypass event
        eligibility.
        <div className="mt-3">
          <Button
            variant="outline"
            size="sm"
            nativeButton={false}
            role="link"
            render={<Link href="/dashboard/profile" />}
          >
            Review participation requirements
          </Button>
        </div>
      </AlertDescription>
    </Alert>
  )
}
