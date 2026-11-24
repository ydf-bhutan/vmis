"use client"

import { StatusBadge } from "@/components/ui/status-badge"
import Link from "next/link"
import { useMyOnboarding } from "../hooks/use-my-onboarding"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"

const reasons: Record<string, string> = {
  ACCOUNT_NOT_ACTIVE: "Your account must be active.",
  EMAIL_NOT_VERIFIED: "Verify your email address.",
  VOLUNTEER_ROLE_NOT_ASSIGNED:
    "Complete the participation requirements in your profile.",
  PROFILE_INCOMPLETE: "Complete your personal details in your profile.",
  ORGANIZATION_MEMBERSHIP_NOT_ACTIVE:
    "Your organization / institution affiliation needs approval or an update.",
  PARENT_GUARDIAN_CONSENT_NOT_VERIFIED:
    "Your required consent needs submission, correction or verification.",
}

export function ParticipationStatus() {
  const query = useMyOnboarding()
  const volunteer = query.data?.volunteer
  const applications = query.data?.coordinator_applications ?? []
  const changesRequested = applications.some(
    ({ status }) => status === "REVISION_REQUIRED"
  )
  const applicationPending = applications.some(
    ({ status }) => status === "PENDING"
  )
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
              ? "Complete your profile"
              : "My volunteering"
            : "My profile"}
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
              Manage your personal details and participation setup.
            </p>
            <Button
              variant="outline"
              nativeButton={false}
              role="link"
              render={<Link href="/dashboard/profile" />}
            >
              View my profile
            </Button>
          </>
        ) : (
          <>
            <StatusBadge>
              {query.data.volunteer.eligible_for_participation
                ? "Participation ready"
                : actionNeeded
                  ? "Setup or review needed"
                  : "Awaiting review"}
            </StatusBadge>
            {query.data.volunteer.eligible_for_participation ? (
              <p className="text-sm text-muted-foreground">
                Your participation requirements are complete.
              </p>
            ) : (
              <dl className="space-y-3 text-sm">
                {[
                  [
                    "Personal details",
                    profileComplete ? "Complete" : "Action needed",
                  ],
                  [
                    "Location and organization / institution",
                    volunteer?.organization_membership_status === "PENDING"
                      ? "Awaiting organization / institution approval"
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
            )}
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
                    render={<Link href="/dashboard/profile" />}
                  >
                    Complete my profile
                  </Button>
                )}
            </div>
          </>
        )}
        {!query.isError && (changesRequested || applicationPending) && (
          <div className="space-y-2 border-t pt-4">
            <p className="text-sm font-medium">
              {changesRequested
                ? "Changes requested on a coordinator application"
                : "Coordinator application awaiting review"}
            </p>
            <Button
              variant="outline"
              nativeButton={false}
              role="link"
              render={<Link href="/dashboard/my-coordinator-applications" />}
            >
              View my applications
            </Button>
          </div>
        )}
      </CardContent>
    </Card>
  )
}
