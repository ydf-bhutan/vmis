"use client"

import Link from "next/link"
import { useMyOnboarding } from "../hooks/use-my-onboarding"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { Skeleton } from "@/components/ui/skeleton"

const reasons: Record<string, string> = {
  ACCOUNT_NOT_ACTIVE: "Your account must be active.",
  EMAIL_NOT_VERIFIED: "Verify your email address.",
  VOLUNTEER_ROLE_NOT_ASSIGNED:
    "Complete participation setup using this account.",
  PROFILE_INCOMPLETE: "Complete your personal profile.",
  ORGANIZATION_MEMBERSHIP_NOT_ACTIVE:
    "Your organization affiliation needs approval or an update.",
  PARENT_GUARDIAN_CONSENT_NOT_VERIFIED:
    "Your required consent needs submission, correction or verification.",
}

export function ParticipationStatus() {
  const query = useMyOnboarding()
  const access = usePermissions()
  const volunteer = query.data?.volunteer
  const profileComplete =
    volunteer?.profile_complete ??
    !volunteer?.blocking_reasons.includes("PROFILE_INCOMPLETE")
  const actionNeeded = volunteer?.blocking_reasons.some(
    (reason) =>
      !(
        reason === "ORGANIZATION_MEMBERSHIP_NOT_ACTIVE" &&
        volunteer.organization_membership_status === "PENDING"
      ) &&
      !(
        reason === "PARENT_GUARDIAN_CONSENT_NOT_VERIFIED" &&
        volunteer.consent_status === "PENDING"
      )
  )
  const otherReasons =
    volunteer?.blocking_reasons.filter(
      (reason) =>
        ![
          "PROFILE_INCOMPLETE",
          "ORGANIZATION_MEMBERSHIP_NOT_ACTIVE",
          "PARENT_GUARDIAN_CONSENT_NOT_VERIFIED",
        ].includes(reason)
    ) ?? []
  return (
    <Card>
      <CardHeader>
        <CardTitle role="heading" aria-level={3}>
          {volunteer?.volunteer_role
            ? !profileComplete
              ? "Your account is ready"
              : "My volunteering"
            : "Volunteer participation"}
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        {query.isPending ? (
          <Skeleton className="h-20 w-full" />
        ) : query.isError ? (
          <div role="alert">
            <p>Could not load your participation requirements.</p>
            <Button variant="outline" onClick={() => void query.refetch()}>
              Try again
            </Button>
          </div>
        ) : !query.data.volunteer.volunteer_role ? (
          <>
            <p className="text-sm text-muted-foreground">
              Volunteering is optional. Complete participation setup if you
              would like to join events using this account.
            </p>
            <Button
              variant="outline"
              nativeButton={false}
              role="link"
              render={<Link href="/dashboard/participation-setup" />}
            >
              Set up volunteering
            </Button>
          </>
        ) : (
          <>
            <Badge
              variant={
                query.data.volunteer.eligible_for_participation
                  ? "active"
                  : "outline"
              }
            >
              {query.data.volunteer.eligible_for_participation
                ? "Participation ready"
                : actionNeeded
                  ? "Setup or review needed"
                  : "Awaiting review"}
            </Badge>
            <p className="text-sm text-muted-foreground">
              {profileComplete
                ? "Your saved participation details are shown below. Each event checks its own requirements."
                : "Welcome to VMIS. Complete your participation details before joining events. You can save your progress and return later."}
            </p>
            <dl className="space-y-3 text-sm">
              {[
                [
                  "Personal details",
                  profileComplete ? "Complete" : "Action needed",
                ],
                [
                  "Location and organization",
                  volunteer?.organization_membership_status === "PENDING"
                    ? "Awaiting organization approval"
                    : volunteer?.organization_membership_status === "ACTIVE"
                      ? "Complete"
                      : volunteer?.blocking_reasons.includes(
                            "ORGANIZATION_MEMBERSHIP_NOT_ACTIVE"
                          )
                        ? "Action needed"
                        : "Not required",
                ],
                ...(volunteer?.consent_required === false
                  ? []
                  : [
                      [
                        "Guardian consent",
                        !profileComplete
                          ? "Checked after personal details"
                          : volunteer?.consent_status === "PENDING"
                            ? "Awaiting consent review"
                            : volunteer?.consent_status === "VERIFIED"
                              ? "Complete"
                              : volunteer?.blocking_reasons.includes(
                                    "PARENT_GUARDIAN_CONSENT_NOT_VERIFIED"
                                  )
                                ? "Action needed"
                                : "Not required",
                      ],
                    ]),
              ].map(([label, status]) => (
                <div
                  key={label}
                  className="flex flex-wrap items-center justify-between gap-2 border-b pb-3 last:border-0 last:pb-0"
                >
                  <dt className="font-medium">{label}</dt>
                  <dd className="text-muted-foreground">{status}</dd>
                </div>
              ))}
            </dl>
            {otherReasons.length > 0 && (
              <ul className="list-disc space-y-2 pl-5 text-sm">
                {otherReasons.map((reason) => (
                  <li key={reason}>
                    {reasons[reason] ??
                      "Review your participation requirements."}
                  </li>
                ))}
              </ul>
            )}
            <div className="flex flex-wrap gap-2">
              {!query.data.volunteer.eligible_for_participation &&
                actionNeeded && (
                  <Button
                    nativeButton={false}
                    role="link"
                    render={<Link href="/dashboard/participation-setup" />}
                  >
                    Complete participation details
                  </Button>
                )}
              {access.can("activities.read") && (
                <Button
                  variant="outline"
                  nativeButton={false}
                  role="link"
                  render={<Link href="/dashboard/volunteer-events" />}
                >
                  Explore events
                </Button>
              )}
            </div>
          </>
        )}
      </CardContent>
    </Card>
  )
}
