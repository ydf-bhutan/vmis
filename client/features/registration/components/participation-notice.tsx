"use client"

import Link from "next/link"
import { ArrowRight, Circle, ClipboardCheck } from "lucide-react"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { BannerPattern } from "@/components/banner-pattern"
import { Button } from "@/components/ui/button"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { useMyOnboarding } from "../hooks/use-my-onboarding"
import {
  canApplyAsVolunteer,
  participationStep,
} from "../lib/participation-step"

function requirementLabels(
  volunteer: NonNullable<
    ReturnType<typeof useMyOnboarding>["data"]
  >["volunteer"],
  roleCodes: readonly string[]
) {
  const labels: Record<string, string> = {
    ACCOUNT_NOT_ACTIVE: "Your account needs to be active",
    EMAIL_NOT_VERIFIED: "Verify your email address",
    VOLUNTEER_ROLE_NOT_ASSIGNED:
      volunteer.application_status === "PENDING"
        ? "Volunteer application awaiting approval"
        : !canApplyAsVolunteer(roleCodes)
          ? "Have a role that includes taking part in events"
          : volunteer.application_status === "REJECTED"
            ? "Review your rejected volunteer application"
            : "Apply as a volunteer and receive approval",
    PROFILE_INCOMPLETE: "Complete your personal details",
    ORGANIZATION_MEMBERSHIP_NOT_ACTIVE:
      volunteer.organization_membership_status === "PENDING"
        ? "Organization / Institution membership awaiting approval"
        : "Review your Organization / Institution membership",
    PARENT_GUARDIAN_CONSENT_NOT_VERIFIED:
      volunteer.consent_status === "PENDING"
        ? "Guardian consent awaiting verification"
        : "Submit or update your guardian consent",
  }
  return volunteer.blocking_reasons.map(
    (reason) => labels[reason] ?? "Review your participation requirements"
  )
}

export function ParticipationNotice() {
  const volunteer = useMyOnboarding().data?.volunteer
  const { data: user } = useCurrentUser()
  if (!volunteer || !user || volunteer.eligible_for_participation) return null
  const { message, action } = participationStep(
    volunteer,
    user.role_codes ?? []
  )

  return (
    <Alert className="mb-5 border-primary/20 bg-primary/5 px-4 py-3 dark:bg-card">
      <BannerPattern />
      <div className="relative flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex min-w-0 items-start gap-3">
          <div className="flex size-10 shrink-0 items-center justify-center rounded-full bg-primary/10 text-primary">
            <ClipboardCheck className="size-5" aria-hidden="true" />
          </div>
          <div className="min-w-0 space-y-1.5">
            <AlertTitle className="text-base font-semibold">
              Get ready to join events
            </AlertTitle>
            <AlertDescription>{message}</AlertDescription>
          </div>
        </div>
        {action && (
          <Button
            className="shrink-0 self-start sm:self-center"
            nativeButton={false}
            render={<Link href={action.href} />}
          >
            {action.label} <ArrowRight aria-hidden="true" />
          </Button>
        )}
      </div>
    </Alert>
  )
}

export function ParticipationRequirementsDialog({
  open,
  onOpenChange,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const volunteer = useMyOnboarding().data?.volunteer
  const roleCodes = useCurrentUser().data?.role_codes ?? []
  const action = volunteer && participationStep(volunteer, roleCodes).action
  const awaitingVolunteerApproval =
    volunteer?.application_status === "PENDING" &&
    volunteer.blocking_reasons.includes("VOLUNTEER_ROLE_NOT_ASSIGNED")
  const requirements = volunteer ? requirementLabels(volunteer, roleCodes) : []
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <div className="flex size-11 items-center justify-center rounded-full bg-primary/10 text-primary">
            <ClipboardCheck className="size-5" aria-hidden="true" />
          </div>
          <DialogTitle>Get ready to participate</DialogTitle>
          <DialogDescription>
            {awaitingVolunteerApproval
              ? "A reviewer needs to approve your volunteer application before you can register. This review is separate from Organization / Institution membership."
              : "Review these requirements before registering for an event."}
          </DialogDescription>
        </DialogHeader>
        {requirements.length > 0 && (
          <ul className="space-y-2 rounded-lg bg-muted/50 p-4 text-sm">
            {requirements.map((requirement, index) => (
              <li
                key={volunteer?.blocking_reasons[index]}
                className="flex gap-2"
              >
                <Circle
                  className="mt-1 size-3 shrink-0 text-primary"
                  aria-hidden="true"
                />
                <span>{requirement}</span>
              </li>
            ))}
          </ul>
        )}
        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            {action ? "Maybe later" : "Close"}
          </Button>
          {action && (
            <Button nativeButton={false} render={<Link href={action.href} />}>
              {action.label}
              <ArrowRight aria-hidden="true" />
            </Button>
          )}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
