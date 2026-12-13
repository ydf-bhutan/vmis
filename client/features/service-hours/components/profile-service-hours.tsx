"use client"

import Link from "next/link"
import Image from "next/image"
import {
  Award,
  ArrowRight,
  Check,
  ChevronLeft,
  ChevronRight,
  Trophy,
} from "lucide-react"
import { useState } from "react"
import { useMutation } from "@tanstack/react-query"
import { toast } from "sonner"
import { PageTitle } from "@/components/page-title"
import { Can } from "@/features/permissions/components/can"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Progress } from "@/components/ui/progress"
import { Skeleton } from "@/components/ui/skeleton"
import { StatusBadge } from "@/components/ui/status-badge"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { CoordinatorContributions } from "./coordinator-contributions"
import { useMyServiceHours } from "../hooks"
import { downloadMyBadgeCertificate, type ServiceHoursOverview } from "../api"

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
  const [badgeCollectionTab, setBadgeCollectionTab] = useState<
    "all" | "earned" | "up-next"
  >("all")
  const [milestoneWindowStartOverride, setMilestoneWindowStartOverride] =
    useState<number | null>(null)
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

  const verifiedHours = Number(data.verified_hours)
  const journey = (
    data.journey ?? [
      ...data.badges.map((badge) => ({
        ...badge,
        display_order: 0,
        progress_percent: Math.min(
          100,
          (verifiedHours / badge.threshold_hours) * 100
        ),
        remaining_hours: 0,
        award_method: "AUTOMATIC" as const,
        is_earned: true,
      })),
      ...data.milestones.map((milestone) => ({
        ...milestone,
        display_order: 0,
        is_earned: false,
      })),
    ]
  )
    .slice()
    .sort(
      (first, second) =>
        first.threshold_hours - second.threshold_hours ||
        first.display_order - second.display_order
    )
  const nextMilestone =
    journey.find((item) => item.threshold_hours > verifiedHours) ??
    journey.find((item) => !item.is_earned)
  const earnedBadges = journey.filter((step) => step.is_earned)
  const upcomingBadges = journey.filter((step) => !step.is_earned)
  const nextBadge = upcomingBadges[0]
  const nextBadgeHours = nextBadge
    ? `${verifiedHours.toLocaleString()} of ${Number(nextBadge.threshold_hours).toLocaleString()} volunteer hours`
    : ""
  const milestoneWindowSize = 5
  const lastMilestoneWindowStart = Math.max(
    0,
    journey.length - milestoneWindowSize
  )
  const defaultMilestoneWindowStart = nextBadge
    ? Math.max(0, journey.indexOf(nextBadge) - 2)
    : lastMilestoneWindowStart
  const milestoneWindowStart = Math.min(
    lastMilestoneWindowStart,
    milestoneWindowStartOverride ?? defaultMilestoneWindowStart
  )
  const visibleMilestones = journey.slice(
    milestoneWindowStart,
    milestoneWindowStart + milestoneWindowSize
  )
  const visibleBadges =
    badgeCollectionTab === "earned"
      ? earnedBadges
      : badgeCollectionTab === "up-next"
        ? upcomingBadges
        : journey
  const profileBadgePreview = [
    ...earnedBadges.slice(-3),
    ...upcomingBadges.slice(0, 3),
  ]

  if (!fullPage) {
    return (
      <Card>
        <CardHeader className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-1.5">
            <CardTitle className="flex items-center gap-2">
              Service hours
            </CardTitle>
            <CardDescription>
              Your verified hours, review status, and badges.
            </CardDescription>
          </div>
          <Button
            nativeButton={false}
            render={<Link href="/dashboard/volunteer-progress" />}
            variant="outline"
            size="sm"
            className="shrink-0 gap-2"
          >
            View progress
            <ArrowRight className="size-4" />
          </Button>
        </CardHeader>
        <CardContent className="space-y-5">
          <dl>
            <div className="rounded-xl bg-muted/50 px-5 py-4">
              <dt className="text-sm font-medium text-muted-foreground">
                Total verified service hours
              </dt>
              <dd className="mt-1 text-3xl font-semibold tracking-tight tabular-nums">
                {Number(
                  data.combined_hours ?? data.verified_hours
                ).toLocaleString()}
                <span className="ml-1.5 text-sm font-normal text-muted-foreground">
                  hours
                </span>
              </dd>
            </div>
            <div className="grid gap-x-6 gap-y-4 px-1 pt-5 sm:grid-cols-3">
              {[
                {
                  label: "Volunteer participation",
                  value: data.verified_hours,
                },
                ...(data.coordinator_hours === undefined
                  ? []
                  : [
                      {
                        label: "Coordinator contributions",
                        value: data.coordinator_hours,
                      },
                    ]),
                {
                  label: "Participation hours pending review",
                  value: data.pending_hours,
                },
              ].map(({ label, value }) => (
                <div key={label} className="min-w-0">
                  <dt className="text-sm text-muted-foreground">{label}</dt>
                  <dd className="mt-1 text-lg font-semibold tabular-nums">
                    {Number(value).toLocaleString()}{" "}
                    <span className="text-sm font-normal text-muted-foreground">
                      hours
                    </span>
                  </dd>
                </div>
              ))}
            </div>
          </dl>
          {nextMilestone && (
            <div className="space-y-2 border-t pt-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="font-medium">Next: {nextMilestone.name}</p>
                <Badge variant="secondary">
                  {nextMilestone.threshold_hours} hours
                </Badge>
              </div>
              <ul
                aria-label="Badge progress"
                className="flex flex-wrap items-center gap-1.5"
              >
                {profileBadgePreview.map((step, index) => {
                  const isNext = step.id === nextMilestone.id

                  return (
                    <li key={step.id} className="flex items-center gap-1.5">
                      <span
                        role="img"
                        title={`${step.name}: ${step.is_earned ? "earned" : isNext ? "up next" : "upcoming"}`}
                        aria-label={`${step.name}: ${step.is_earned ? "earned" : isNext ? "up next" : "upcoming"}`}
                        className={`relative grid size-10 shrink-0 place-items-center rounded-lg border p-1 ${
                          step.is_earned
                            ? "border-border bg-background"
                            : isNext
                              ? "border-primary/40 bg-accent/30"
                              : "border-border bg-muted/40 opacity-65"
                        }`}
                      >
                        {step.artwork_url ? (
                          <Image
                            src={step.artwork_url}
                            alt=""
                            width={32}
                            height={32}
                            unoptimized
                            className="size-8 object-contain"
                          />
                        ) : (
                          <Award
                            aria-hidden="true"
                            className="size-5 text-muted-foreground"
                          />
                        )}
                        {step.is_earned && (
                          <Check
                            aria-hidden="true"
                            className="absolute -right-1 -bottom-1 size-4 rounded-full border border-background bg-background p-0.5 text-emerald-700"
                          />
                        )}
                      </span>
                      {index < profileBadgePreview.length - 1 && (
                        <span
                          aria-hidden="true"
                          className="h-px w-3 bg-border"
                        />
                      )}
                    </li>
                  )
                })}
                {journey.length > profileBadgePreview.length && (
                  <li className="ml-1 text-xs text-muted-foreground">
                    +{journey.length - profileBadgePreview.length} more
                  </li>
                )}
              </ul>
            </div>
          )}
        </CardContent>
      </Card>
    )
  }

  const hasCoordinatorService =
    Number(data.coordinator_hours) > 0 ||
    Boolean(
      user?.role_codes?.some(
        (role) =>
          role === "CLUSTER_COORDINATOR" || role === "DZONGKHAG_COORDINATOR"
      )
    )

  return (
    <div className={pageClassName}>
      <ServiceProgressTitle />
      <ServiceHoursSummary
        data={data}
        hasCoordinatorService={hasCoordinatorService}
      />

      <section aria-labelledby="next-milestone-heading">
        <Card>
          <CardHeader className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
            <h2 id="next-milestone-heading" className="text-base font-semibold">
              Next milestone
            </h2>
            <Can permission="activities.read">
              <Button
                size="sm"
                role="link"
                nativeButton={false}
                render={<Link href="/dashboard/volunteer-events" />}
              >
                Find an activity
                <ArrowRight aria-hidden="true" data-icon="inline-end" />
              </Button>
            </Can>
          </CardHeader>
          <CardContent>
            {nextBadge ? (
              <div className="space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1">
                  <div className="flex min-w-0 items-center gap-2">
                    {nextBadge.artwork_url && (
                      <BadgeArtwork source={nextBadge.artwork_url} />
                    )}
                    <p
                      id="next-badge-name"
                      className="font-medium wrap-anywhere"
                    >
                      {nextBadge.name}
                    </p>
                  </div>
                  <p className="text-muted-foreground tabular-nums">
                    {nextBadgeHours}
                  </p>
                </div>
                <Progress
                  value={nextBadge.progress_percent}
                  aria-labelledby="next-badge-name"
                  getAriaValueText={() => nextBadgeHours}
                  className="[&_[data-slot=progress-indicator]]:bg-primary-button"
                />
                {Number(nextBadge.remaining_hours) === 0 && (
                  <p className="text-muted-foreground">
                    {nextBadge.award_method === "MANUAL"
                      ? "Threshold reached. Ready for badge review."
                      : "Threshold reached. Badge award pending."}
                  </p>
                )}
              </div>
            ) : (
              <p className="text-muted-foreground">
                {journey.length > 0
                  ? "You’ve earned all current milestone badges."
                  : "No volunteer-hour milestones are currently configured."}
              </p>
            )}
          </CardContent>
        </Card>
      </section>

      <CoordinatorContributions hideWhenEmpty={!hasCoordinatorService} />

      <section aria-labelledby="milestones-heading">
        <Card>
          <CardHeader className="flex flex-wrap items-center justify-between gap-2">
            <h2 id="milestones-heading" className="text-base font-semibold">
              Volunteer milestones
            </h2>
            {journey.length > milestoneWindowSize && (
              <div className="flex flex-wrap items-center gap-2">
                <span
                  className="text-muted-foreground tabular-nums"
                  aria-live="polite"
                >
                  {milestoneWindowStart + 1}–
                  {milestoneWindowStart + visibleMilestones.length} of{" "}
                  {journey.length}
                </span>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={milestoneWindowStart === 0}
                  onClick={() =>
                    setMilestoneWindowStartOverride(
                      Math.max(0, milestoneWindowStart - milestoneWindowSize)
                    )
                  }
                >
                  <ChevronLeft aria-hidden="true" data-icon="inline-start" />
                  Previous
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={milestoneWindowStart >= lastMilestoneWindowStart}
                  onClick={() =>
                    setMilestoneWindowStartOverride(
                      Math.min(
                        lastMilestoneWindowStart,
                        milestoneWindowStart + milestoneWindowSize
                      )
                    )
                  }
                >
                  Next
                  <ChevronRight aria-hidden="true" data-icon="inline-end" />
                </Button>
              </div>
            )}
          </CardHeader>
          <CardContent>
            {journey.length ? (
              <ol className="divide-y">
                {visibleMilestones.map((step) => (
                  <li
                    key={step.id}
                    className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 py-2 first:pt-0 last:pb-0"
                  >
                    <div className="min-w-0">
                      <p className="font-medium wrap-anywhere">{step.name}</p>
                      <p className="text-muted-foreground tabular-nums">
                        {Number(step.threshold_hours).toLocaleString()}{" "}
                        volunteer hours
                      </p>
                    </div>
                    <StatusBadge>
                      {step.is_earned
                        ? "Earned"
                        : Number(step.remaining_hours) === 0
                          ? "Reached"
                          : step.id === nextBadge?.id
                            ? "Up next"
                            : "Upcoming"}
                    </StatusBadge>
                  </li>
                ))}
              </ol>
            ) : (
              <p className="text-muted-foreground">No milestones to show.</p>
            )}
          </CardContent>
        </Card>
      </section>

      <section
        aria-labelledby="badge-collection-heading"
        className="min-w-0 space-y-3"
      >
        <h2 id="badge-collection-heading" className="text-base font-semibold">
          Badge collection
        </h2>
        <Tabs
          value={badgeCollectionTab}
          onValueChange={(value) =>
            setBadgeCollectionTab(value as typeof badgeCollectionTab)
          }
        >
          <TabsList aria-label="Badge collection filters">
            <TabsTrigger value="all">All badges</TabsTrigger>
            <TabsTrigger value="earned">Earned</TabsTrigger>
            <TabsTrigger value="up-next">Upcoming</TabsTrigger>
          </TabsList>
          <TabsContent value={badgeCollectionTab} className="mt-2">
            {visibleBadges.length > 0 ? (
              <ul className="divide-y rounded-xl border bg-card px-4">
                {visibleBadges.map((step) => (
                  <li
                    key={step.id}
                    className="flex flex-wrap items-center gap-x-3 gap-y-2 py-3"
                  >
                    <BadgeArtwork source={step.artwork_url} />
                    <div className="min-w-0 flex-1 basis-32">
                      <h3 className="font-medium wrap-anywhere">{step.name}</h3>
                      {step.description && (
                        <p className="wrap-anywhere text-muted-foreground">
                          {step.description}
                        </p>
                      )}
                    </div>
                    <StatusBadge>
                      {step.is_earned
                        ? "Earned"
                        : Number(step.remaining_hours) === 0
                          ? step.award_method === "MANUAL"
                            ? "Ready for review"
                            : "Award pending"
                          : `${Number(step.remaining_hours).toLocaleString()} h remaining`}
                    </StatusBadge>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="rounded-xl border bg-card p-4 text-muted-foreground">
                {badgeCollectionTab === "earned"
                  ? "No earned badges yet."
                  : badgeCollectionTab === "up-next"
                    ? "No upcoming badges."
                    : "No badges to show."}
              </p>
            )}
          </TabsContent>
        </Tabs>
      </section>

      {data.badges.some((badge) => badge.certificate_status) && (
        <Card>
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
  )
}

function ServiceHoursSummary({
  data,
  hasCoordinatorService,
}: {
  data: ServiceHoursOverview
  hasCoordinatorService: boolean
}) {
  const hasCoordinatorHours =
    hasCoordinatorService &&
    data.coordinator_hours != null &&
    data.combined_hours != null

  return (
    <section aria-label="Service hours summary">
      <Card>
        <CardContent>
          <dl className="grid grid-cols-2 gap-x-4 sm:gap-x-6">
            <div className="row-span-2 grid min-w-0 grid-rows-subgrid">
              <dt className="font-medium text-muted-foreground">
                {hasCoordinatorHours
                  ? "Combined verified hours"
                  : "Verified volunteer hours"}
              </dt>
              <dd className="mt-1 text-2xl font-semibold tabular-nums">
                {Number(
                  hasCoordinatorHours
                    ? data.combined_hours
                    : data.verified_hours
                ).toLocaleString()}
              </dd>
            </div>
            <div className="row-span-2 grid min-w-0 grid-rows-subgrid">
              <dt className="font-medium text-muted-foreground">
                Volunteer hours awaiting review
              </dt>
              <dd className="mt-1 text-2xl font-semibold tabular-nums">
                {Number(data.pending_hours).toLocaleString()}
              </dd>
            </div>
          </dl>
          {hasCoordinatorHours && (
            <dl className="mt-3 grid grid-cols-2 gap-x-4 border-t pt-3 sm:gap-x-6">
              <div className="min-w-0">
                <dt className="text-muted-foreground">
                  Verified volunteer hours
                </dt>
                <dd className="font-medium tabular-nums">
                  {Number(data.verified_hours).toLocaleString()}
                </dd>
              </div>
              <div className="min-w-0">
                <dt className="text-muted-foreground">
                  Verified coordinator hours
                </dt>
                <dd className="font-medium tabular-nums">
                  {Number(data.coordinator_hours).toLocaleString()}
                </dd>
              </div>
            </dl>
          )}
        </CardContent>
      </Card>
    </section>
  )
}

function BadgeArtwork({ source }: { source: string | null }) {
  return source ? (
    <Image
      src={source}
      alt=""
      width={32}
      height={32}
      unoptimized
      className="size-8 shrink-0 object-contain"
    />
  ) : (
    <Award
      aria-hidden="true"
      className="size-5 shrink-0 text-muted-foreground"
    />
  )
}
