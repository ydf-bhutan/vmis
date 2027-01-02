"use client"

import { Trophy } from "lucide-react"
import { useMutation } from "@tanstack/react-query"
import { toast } from "sonner"
import { PageTitle } from "@/components/page-title"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { SettingsNotice } from "@/components/settings"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { StatusBadge } from "@/components/ui/status-badge"
import { BadgeJourneyPath } from "./badge-journey-path"
import { CoordinatorContributions } from "./coordinator-contributions"
import { NextMilestoneCard } from "./next-milestone-card"
import { ProfileServiceSummary } from "./profile-service-summary"
import { ServiceHoursBreakdown } from "./service-hours-breakdown"
import { useMyServiceHours } from "../hooks"
import { badgeServiceHours, getBadgeJourney } from "../badge-journey"
import { downloadMyBadgeCertificate } from "../api"

const pageClassName =
  "mx-auto w-full min-w-0 max-w-[1500px] space-y-6 p-5 sm:p-7 lg:p-8"

function ServiceProgressTitle() {
  return (
    <header className="space-y-1">
      <PageTitle icon={Trophy}>Service Progress</PageTitle>
      <p className="text-sm text-muted-foreground">
        Track your verified hours, reviews, and badges.
      </p>
    </header>
  )
}

export function ProfileServiceHours({
  fullPage = false,
}: {
  fullPage?: boolean
}) {
  const query = useMyServiceHours()
  const { data: user } = useCurrentUser()
  const certificateDownload = useMutation({
    mutationFn: downloadMyBadgeCertificate,
    onSuccess: (blob) => {
      const url = URL.createObjectURL(blob)
      const anchor = document.createElement("a")
      anchor.href = url
      anchor.download = "VMIS-badge-certificate.pdf"
      document.body.append(anchor)
      anchor.click()
      anchor.remove()
      window.setTimeout(() => URL.revokeObjectURL(url), 1000)
    },
    onError: (error) =>
      toast.error(error.message || "Could not download the certificate."),
  })
  if (query.isPending)
    return fullPage ? (
      <div className={pageClassName}>
        <ServiceProgressTitle />
        <div role="status" className="space-y-6">
          <span className="sr-only">Loading service progress</span>
          <Skeleton className="h-24 w-full" />
          <Skeleton className="h-32 w-full" />
        </div>
      </div>
    ) : (
      <Card>
        <CardContent className="space-y-3 p-6">
          <Skeleton className="h-6 w-48" />
          <Skeleton className="h-20 w-full" />
        </CardContent>
      </Card>
    )
  if (query.isError)
    return fullPage ? (
      <div className={pageClassName}>
        <ServiceProgressTitle />
        <Card>
          <CardContent className="p-6">
            <p role="alert" className="text-sm text-muted-foreground">
              Your service progress could not be loaded.
            </p>
            <Button
              className="mt-3"
              variant="outline"
              size="sm"
              onClick={() => void query.refetch()}
            >
              Try again
            </Button>
          </CardContent>
        </Card>
      </div>
    ) : (
      <Card>
        <CardContent className="p-6">
          <p className="text-sm text-muted-foreground">
            Your volunteer-hour progress could not be loaded.
          </p>
          <Button
            className="mt-3"
            variant="outline"
            size="sm"
            onClick={() => void query.refetch()}
          >
            Try again
          </Button>
        </CardContent>
      </Card>
    )

  const data = query.data
  if (!data) return null

  const verifiedHours = badgeServiceHours(data)
  const journey = getBadgeJourney(data)
  const nextBadge = journey.find((step) => !step.is_earned)

  if (!fullPage)
    return <ProfileServiceSummary data={data} nextBadge={nextBadge} />

  const hasCoordinatorService =
    Number(data.coordinator_hours) > 0 ||
    Boolean(
      user?.role_codes?.some(
        (role) =>
          role === "CLUSTER_COORDINATOR" || role === "DZONGKHAG_COORDINATOR"
      )
    )

  const hasCertificates = data.badges.some((badge) => badge.certificate_status)

  const canEarn = data.can_earn !== false
  const adminNotice = !canEarn && (
    <SettingsNotice>
      <p className="font-medium">
        Administrators don&apos;t earn service hours or badges
      </p>
      <p className="text-muted-foreground">
        {verifiedHours > 0 || data.badges.length > 0
          ? "This page shows only what you earned before you became an administrator."
          : "You can still join events. Your attendance is recorded, but no hours are added."}
      </p>
    </SettingsNotice>
  )
  if (!canEarn && !verifiedHours && !data.badges.length)
    return (
      <div className={pageClassName}>
        <ServiceProgressTitle />
        {adminNotice}
      </div>
    )

  return (
    <div className={pageClassName}>
      <ServiceProgressTitle />
      {adminNotice}
      <div
        className={
          canEarn
            ? "grid gap-6 lg:grid-cols-[minmax(0,5fr)_minmax(0,3fr)]"
            : undefined
        }
      >
        {canEarn && (
          <NextMilestoneCard
            data={data}
            journey={journey}
            nextBadge={nextBadge}
          />
        )}
        <ServiceHoursBreakdown
          data={data}
          hasCoordinatorService={hasCoordinatorService}
        />
      </div>

      {(canEarn || journey.length > 0) && (
        <BadgeJourneyPath
          journey={journey}
          nextBadge={nextBadge}
          verifiedHours={verifiedHours}
        />
      )}

      <CoordinatorContributions hideWhenEmpty={!hasCoordinatorService} />

      <div
        className={
          hasCertificates
            ? "grid items-start gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]"
            : "grid gap-6"
        }
      >
        {hasCertificates && (
          <Card className="lg:order-last">
            <CardHeader>
              <h2 className="text-base font-semibold">Badge certificates</h2>
            </CardHeader>
            <CardContent>
              <ul className="divide-y">
                {data.badges
                  .filter((badge) => badge.certificate_status)
                  .map((badge) => (
                    <li
                      key={badge.id}
                      className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0 last:pb-0"
                    >
                      <span className="min-w-0 font-medium wrap-anywhere">
                        {badge.certificate_badge_name ?? badge.name}
                      </span>
                      {badge.certificate_status === "ISSUED" ? (
                        <Button
                          variant="outline"
                          size="sm"
                          aria-label={`Download certificate for ${badge.certificate_badge_name ?? badge.name}`}
                          disabled={certificateDownload.isPending}
                          onClick={() => certificateDownload.mutate(badge.id)}
                        >
                          {certificateDownload.isPending &&
                          certificateDownload.variables === badge.id
                            ? "Downloading…"
                            : "Download certificate"}
                        </Button>
                      ) : (
                        <StatusBadge>Issuing</StatusBadge>
                      )}
                    </li>
                  ))}
              </ul>
            </CardContent>
          </Card>
        )}
        <section className="space-y-3" aria-labelledby="activity-heading">
          <h2 id="activity-heading" className="text-base font-semibold">
            Volunteer activity history
          </h2>
          {data.entries.length > 0 ? (
            <ul className="divide-y rounded-xl border bg-card px-4 text-sm">
              {data.entries.map((entry) => (
                <li
                  key={`${entry.event_id}-${entry.status}`}
                  className="flex flex-wrap items-center justify-between gap-3 py-4"
                >
                  <div className="min-w-0">
                    <p className="font-medium wrap-anywhere">
                      {entry.event_title}
                    </p>
                    <p className="text-sm text-muted-foreground">
                      {entry.source === "EVENT_CREDIT"
                        ? "Event volunteer-hour credit"
                        : entry.source === "MANUAL"
                          ? "Coordinator entered volunteer hours"
                          : "Check-in and check-out"}
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-3">
                    <StatusBadge>
                      {entry.status === "VERIFIED"
                        ? "Verified"
                        : entry.status === "PENDING"
                          ? "In review"
                          : "Needs follow-up"}
                    </StatusBadge>
                    <span className="font-medium tabular-nums">
                      {Number(entry.hours).toLocaleString()} h
                    </span>
                  </div>
                </li>
              ))}
            </ul>
          ) : (
            <p className="rounded-xl border p-4 text-sm text-muted-foreground">
              Your event volunteer hours will appear here after an event is
              completed.
            </p>
          )}
        </section>
      </div>
    </div>
  )
}
