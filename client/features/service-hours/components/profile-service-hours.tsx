"use client"

import Link from "next/link"
import Image from "next/image"
import {
  Award,
  ArrowRight,
  Check,
  ChevronLeft,
  ChevronRight,
  Clock3,
  Flag,
  Mountain,
  Trophy,
  UsersRound,
} from "lucide-react"
import { useState } from "react"
import { PageTitle } from "@/components/page-title"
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

const artworkColorCache = new Map<string, Promise<string | null>>()

function getArtworkColor(source: string) {
  const cached = artworkColorCache.get(source)
  if (cached) return cached

  const colorPromise = new Promise<string | null>((resolve) => {
    const image = new window.Image()
    image.crossOrigin = "anonymous"
    image.onload = () => {
      try {
        const canvas = document.createElement("canvas")
        canvas.width = 32
        canvas.height = 32
        const context = canvas.getContext("2d", { willReadFrequently: true })
        if (!context) {
          resolve(null)
          return
        }

        context.drawImage(image, 0, 0, canvas.width, canvas.height)
        const pixels = context.getImageData(
          0,
          0,
          canvas.width,
          canvas.height
        ).data
        const vividColors = new Map<string, { count: number; rgb: number[] }>()
        const neutralColors = new Map<
          string,
          { count: number; rgb: number[] }
        >()

        for (let index = 0; index < pixels.length; index += 4) {
          const red = pixels[index]
          const green = pixels[index + 1]
          const blue = pixels[index + 2]
          const alpha = pixels[index + 3]
          if (alpha < 128) continue

          const brightness = (red + green + blue) / 3
          if (brightness > 246 || brightness < 18) continue

          const key = [red, green, blue]
            .map((channel) => Math.floor(channel / 32))
            .join("-")
          const colors =
            Math.max(red, green, blue) - Math.min(red, green, blue) > 35
              ? vividColors
              : neutralColors
          const bucket = colors.get(key)
          if (bucket) {
            bucket.count += alpha
            bucket.rgb[0] += red * alpha
            bucket.rgb[1] += green * alpha
            bucket.rgb[2] += blue * alpha
          } else {
            colors.set(key, {
              count: alpha,
              rgb: [red * alpha, green * alpha, blue * alpha],
            })
          }
        }

        const colors = vividColors.size > 0 ? vividColors : neutralColors
        const dominant = [...colors.values()].sort(
          (first, second) => second.count - first.count
        )[0]
        if (!dominant) {
          resolve(null)
          return
        }

        resolve(
          `#${dominant.rgb
            .map((channel) =>
              Math.round(channel / dominant.count)
                .toString(16)
                .padStart(2, "0")
            )
            .join("")}`
        )
      } catch {
        resolve(null)
      }
    }
    image.onerror = () => resolve(null)
    image.src = source
  })

  artworkColorCache.set(source, colorPromise)
  return colorPromise
}

export function ProfileServiceHours({
  fullPage = false,
}: {
  fullPage?: boolean
}) {
  const [artworkColors, setArtworkColors] = useState<Record<string, string>>({})
  const [badgeCollectionTab, setBadgeCollectionTab] = useState<
    "all" | "earned" | "up-next"
  >("all")
  const [milestoneWindowStartOverride, setMilestoneWindowStartOverride] =
    useState<number | null>(null)
  const query = useMyServiceHours()
  if (query.isPending)
    return fullPage ? (
      <main className="mx-auto w-full max-w-none space-y-6 p-5 sm:p-7 lg:p-8">
        <div className="space-y-2">
          <PageTitle icon={Trophy}>Volunteer Progress</PageTitle>
          <Skeleton className="h-5 w-96 max-w-full" />
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <Skeleton className="h-28" />
          <Skeleton className="h-28" />
        </div>
        <Skeleton className="h-52" />
      </main>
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
      <main className="mx-auto w-full max-w-none space-y-6 p-5 sm:p-7 lg:p-8">
        <div className="space-y-2">
          <PageTitle icon={Trophy}>Volunteer Progress</PageTitle>
          <p className="text-sm text-muted-foreground">
            Follow your verified hours, pending attendance reviews, and badges.
          </p>
        </div>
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
      </main>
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
  ).sort(
    (first, second) =>
      first.threshold_hours - second.threshold_hours ||
      first.display_order - second.display_order
  )
  const nextMilestone =
    journey.find((item) => item.threshold_hours > verifiedHours) ??
    journey.find((item) => !item.is_earned)
  const lastEarnedBadge = data.badges[data.badges.length - 1]
  const earnedBadges = journey.filter((step) => step.is_earned)
  const upcomingBadges = journey.filter((step) => !step.is_earned)
  const nextBadge = upcomingBadges[0]
  const currentMilestoneIndex = journey.findIndex(
    (step) => step.threshold_hours >= verifiedHours
  )
  const currentMilestoneIsExact =
    currentMilestoneIndex >= 0 &&
    journey[currentMilestoneIndex].threshold_hours === verifiedHours
  const milestonePath = [
    ...journey.map((step, index) => ({
      type: "milestone" as const,
      step,
      order:
        index +
        (currentMilestoneIndex >= 0 &&
        !currentMilestoneIsExact &&
        index >= currentMilestoneIndex
          ? 1
          : 0),
      isCurrent: currentMilestoneIsExact && index === currentMilestoneIndex,
    })),
    ...(!currentMilestoneIsExact
      ? [
          {
            type: "current" as const,
            order:
              currentMilestoneIndex >= 0
                ? currentMilestoneIndex
                : journey.length,
          },
        ]
      : []),
  ].sort((first, second) => first.order - second.order)
  const milestoneWindowSize = 5
  const currentPositionIndex = Math.max(
    0,
    milestonePath.findIndex((item) => item.type === "current" || item.isCurrent)
  )
  const lastMilestoneWindowStart = Math.max(
    0,
    milestonePath.length - milestoneWindowSize
  )
  const defaultMilestoneWindowStart = Math.min(
    lastMilestoneWindowStart,
    Math.max(0, currentPositionIndex - Math.floor(milestoneWindowSize / 2))
  )
  const milestoneWindowStart = Math.min(
    lastMilestoneWindowStart,
    Math.max(0, milestoneWindowStartOverride ?? defaultMilestoneWindowStart)
  )
  const visibleMilestones = milestonePath.slice(
    milestoneWindowStart,
    milestoneWindowStart + milestoneWindowSize
  )
  const visibleBadges =
    badgeCollectionTab === "earned"
      ? earnedBadges
      : badgeCollectionTab === "up-next"
        ? upcomingBadges
        : journey
  const earnedJourneyCount = earnedBadges.length
  const currentJourneyIndex = journey.findIndex((step) => !step.is_earned)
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

  return (
    <main className="mx-auto w-full max-w-none space-y-6 p-5 sm:p-7 lg:p-8">
      <div className="space-y-2">
        <PageTitle icon={Trophy}>Volunteer Progress</PageTitle>
        <p className="text-sm text-muted-foreground">
          Track your verified volunteer hours, attendance reviews, milestones,
          and badges earned through events.
        </p>
      </div>

      <section
        aria-labelledby="journey-heading"
        className="grid overflow-hidden rounded-xl border border-border bg-accent/20 lg:min-h-[340px] lg:grid-cols-[minmax(0,0.95fr)_minmax(0,1.05fr)]"
      >
        <div className="flex flex-col justify-center gap-5 p-6 sm:p-8 lg:p-10">
          <p className="flex items-center gap-2 text-xs font-semibold tracking-[0.14em] text-muted-foreground uppercase">
            <span
              aria-hidden="true"
              className="size-2 rounded-full bg-primary"
            />
            {lastEarnedBadge
              ? `BADGE EARNED - ${lastEarnedBadge.name}`
              : "YOUR VOLUNTEER JOURNEY"}
          </p>
          <div className="space-y-3">
            <h2
              id="journey-heading"
              className="max-w-xl text-2xl leading-tight font-bold tracking-tight sm:text-3xl"
            >
              Good things grow when you show up.
            </h2>
            <p className="max-w-lg text-sm leading-6 text-muted-foreground sm:text-base">
              You’re making a difference, one hour at a time. Your next chapter
              is closer than you think.
            </p>
          </div>

          {nextBadge ? (
            <div className="max-w-xl space-y-4">
              <div className="flex items-center gap-3">
                <div className="grid size-12 shrink-0 place-items-center rounded-2xl border border-border bg-background/90">
                  {nextBadge.artwork_url ? (
                    <Image
                      src={nextBadge.artwork_url}
                      alt=""
                      width={36}
                      height={36}
                      unoptimized
                      className="size-9 object-contain"
                    />
                  ) : (
                    <Award aria-hidden="true" className="size-6 text-primary" />
                  )}
                </div>
                <p className="text-sm font-medium text-muted-foreground">
                  Your next little win: <strong>{nextBadge.name}</strong>
                </p>
              </div>
              <p className="text-sm leading-6 text-muted-foreground">
                {nextBadge.remaining_hours > 0 ? (
                  <>
                    You’re {Number(nextBadge.remaining_hours).toLocaleString()}{" "}
                    volunteer hours away from your{" "}
                    <strong>{nextBadge.name}</strong> badge.
                  </>
                ) : nextBadge.award_method === "MANUAL" ? (
                  <>
                    You’ve reached the <strong>{nextBadge.name}</strong>{" "}
                    milestone. It is ready for programme review.
                  </>
                ) : (
                  <>
                    Your <strong>{nextBadge.name}</strong> badge is being
                    processed.
                  </>
                )}
              </p>
              <div className="space-y-2">
                <div className="flex items-center justify-between gap-3 text-sm">
                  <span>Volunteer hours</span>
                  <span className="font-semibold">
                    {verifiedHours.toLocaleString()} /{" "}
                    {Number(nextBadge.threshold_hours).toLocaleString()}
                  </span>
                </div>
                <Progress
                  value={nextBadge.progress_percent}
                  aria-label={nextBadge.name + " badge progress"}
                  className="[&_[data-slot=progress-indicator]]:bg-primary [&_[data-slot=progress-track]]:bg-muted"
                />
              </div>
              <Button
                nativeButton={false}
                render={<Link href="/dashboard/volunteer-events" />}
                className="w-full gap-2 sm:w-fit"
              >
                Find my next activity
                <ArrowRight aria-hidden="true" className="size-4" />
              </Button>
            </div>
          ) : (
            <div className="max-w-xl space-y-4">
              <p className="text-sm leading-6 text-muted-foreground">
                {journey.length > 0
                  ? `${verifiedHours.toLocaleString()} verified volunteer hours are moving you along your personal milestone path.`
                  : `${verifiedHours.toLocaleString()} verified volunteer hours so far. Badge milestones will appear here when configured.`}
              </p>
              <Button
                nativeButton={false}
                render={<Link href="/dashboard/volunteer-events" />}
                className="w-full gap-2 sm:w-fit"
              >
                Find my next activity
                <ArrowRight aria-hidden="true" className="size-4" />
              </Button>
            </div>
          )}
        </div>

        <div className="relative min-h-56 sm:min-h-72 lg:min-h-full">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute top-5 left-5 z-10 text-muted-foreground sm:top-7 sm:left-8"
          >
            <p className="font-serif text-[0.9375rem] leading-tight text-primary-text italic sm:text-[1.125rem]">
              small steps,
              <br />
              beautiful things.
            </p>
            <svg
              viewBox="0 0 130 55"
              className="mt-1 ml-8 h-10 w-28 text-primary-text sm:ml-12 sm:h-12 sm:w-32"
              fill="none"
            >
              <path
                d="M7 4c7 23 19 33 43 34 21 1 42-5 65-15m0 0-18-2m18 2-12 14"
                stroke="currentColor"
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth="1.6"
              />
            </svg>
          </div>
          <Image
            src="/images/volunteer-progress-journey.svg"
            alt=""
            aria-hidden="true"
            fill
            priority
            sizes="(min-width: 1024px) 50vw, 100vw"
            unoptimized
            className="object-contain object-bottom lg:object-right-bottom"
          />
          <div className="absolute right-4 bottom-4 rounded-xl border border-border bg-background/90 px-4 py-2 text-xs font-medium sm:right-8 sm:bottom-6">
            Your story is still unfolding
          </div>
        </div>
      </section>

      <section
        aria-label="Volunteer hours"
        className="grid gap-4 sm:grid-cols-2"
      >
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-base font-medium text-muted-foreground">
              Verified volunteer hours
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-[2.025rem] leading-10 font-semibold tracking-tight">
              {Number(data.verified_hours).toLocaleString()}
            </p>
            <p className="mt-1 text-sm text-muted-foreground">
              Counted toward your badges and milestones
            </p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="flex items-center gap-2 text-base font-medium text-muted-foreground">
              <Clock3 className="size-4" />
              Awaiting coordinator review
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-[2.025rem] leading-10 font-semibold tracking-tight">
              {Number(data.pending_hours).toLocaleString()}
              <span className="ml-2 text-base font-normal">hours</span>
            </p>
            <p className="mt-1 text-sm text-muted-foreground">
              Added to your verified total after attendance is confirmed.
            </p>
          </CardContent>
        </Card>
      </section>

      <CoordinatorHourTotals
        coordinator={data.coordinator_hours}
        combined={data.combined_hours ?? data.verified_hours}
      />
      <CoordinatorContributions />

      <section
        aria-label="Volunteer milestones"
        className="grid min-w-0 grid-cols-1"
      >
        <div className="min-w-0 rounded-xl border bg-card p-5 sm:p-6">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <h2 className="text-lg font-semibold">Your milestones</h2>
              <p className="mt-1 text-sm text-muted-foreground">
                See the hour targets you have reached and what comes next.
              </p>
            </div>
            {milestonePath.length > milestoneWindowSize && (
              <div className="flex flex-wrap items-center gap-2">
                <span className="mr-1 text-sm text-muted-foreground">
                  {milestoneWindowStart + 1}–
                  {Math.min(
                    milestoneWindowStart + milestoneWindowSize,
                    milestonePath.length
                  )}{" "}
                  of {milestonePath.length}
                </span>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={milestoneWindowStart === 0}
                  onClick={() =>
                    setMilestoneWindowStartOverride(
                      Math.max(0, milestoneWindowStart - 3)
                    )
                  }
                >
                  <ChevronLeft aria-hidden="true" className="size-4" />
                  Previous
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={milestoneWindowStart >= lastMilestoneWindowStart}
                  onClick={() =>
                    setMilestoneWindowStartOverride(
                      Math.min(
                        lastMilestoneWindowStart,
                        milestoneWindowStart + 3
                      )
                    )
                  }
                >
                  Next
                  <ChevronRight aria-hidden="true" className="size-4" />
                </Button>
              </div>
            )}
          </div>
          <ol className="relative mt-6 grid grid-cols-1 gap-5 before:absolute before:top-3 before:bottom-3 before:left-3 before:w-px before:bg-border before:content-[''] lg:grid-cols-5 lg:gap-3 lg:before:top-3 lg:before:right-[10%] lg:before:bottom-auto lg:before:left-[10%] lg:before:h-px lg:before:w-auto">
            {visibleMilestones.map((item) => {
              const isCurrent = item.type === "current" || item.isCurrent
              const isReached =
                item.type === "milestone" &&
                item.step.threshold_hours <= verifiedHours
              const isNext =
                item.type === "milestone" &&
                !isReached &&
                item.step.id === nextMilestone?.id

              return (
                <li
                  key={
                    item.type === "current" ? "current-position" : item.step.id
                  }
                  className="relative z-10 flex items-start gap-3 lg:flex-col lg:items-center lg:text-center"
                >
                  <span
                    className={`grid size-6 shrink-0 place-items-center rounded-full border ${
                      isCurrent
                        ? "-ml-0.5 size-7 border-2 border-primary bg-background text-primary ring-4 ring-accent"
                        : isReached
                          ? "border-primary bg-primary text-primary-foreground"
                          : "border-border bg-background text-muted-foreground"
                    }`}
                  >
                    {isCurrent ? (
                      <UsersRound aria-hidden="true" className="size-3.5" />
                    ) : isReached ? (
                      <Check aria-hidden="true" className="size-3.5" />
                    ) : (
                      <Flag aria-hidden="true" className="size-3" />
                    )}
                  </span>
                  <div className="min-w-0 flex-1 pb-1 lg:w-full lg:flex-none lg:pb-0">
                    {item.type === "current" ? (
                      <>
                        <div className="flex flex-wrap items-center gap-2">
                          <p className="font-semibold">
                            {verifiedHours.toLocaleString()} hours
                          </p>
                          <Badge variant="outline">You are here</Badge>
                        </div>
                        <p className="mt-1 text-sm text-muted-foreground">
                          Your current verified hours
                        </p>
                      </>
                    ) : (
                      <>
                        <div className="flex flex-wrap items-center gap-2">
                          <p className="font-semibold">
                            {Number(item.step.threshold_hours).toLocaleString()}{" "}
                            hours
                          </p>
                          {item.isCurrent ? (
                            <Badge variant="outline">You are here</Badge>
                          ) : isNext ? (
                            <Badge variant="secondary">Up next</Badge>
                          ) : null}
                        </div>
                        <p className="mt-1 text-sm text-muted-foreground">
                          {item.step.name}
                        </p>
                        <p className="mt-1 text-xs text-muted-foreground">
                          {isReached
                            ? "Reached"
                            : `${Number(item.step.threshold_hours - verifiedHours).toLocaleString()} hours to go`}
                        </p>
                      </>
                    )}
                  </div>
                </li>
              )
            })}
          </ol>
        </div>
      </section>

      <section
        aria-labelledby="badge-collection-heading"
        className="min-w-0 space-y-5"
      >
        <div className="min-w-0 space-y-5">
          <div>
            <div className="mt-2 flex flex-wrap items-center gap-3">
              <h2
                id="badge-collection-heading"
                className="text-[1.2rem] font-bold tracking-tight sm:text-2xl"
              >
                Your badge collection
              </h2>
              <Badge className="border border-border bg-secondary text-secondary-foreground">
                {earnedJourneyCount}/{journey.length}
              </Badge>
            </div>
            <p className="mt-2 text-sm text-muted-foreground">
              Each one tells a story of the difference you make.
            </p>
          </div>

          <Tabs
            value={badgeCollectionTab}
            onValueChange={(value) =>
              setBadgeCollectionTab(value as typeof badgeCollectionTab)
            }
            className="w-full"
          >
            <TabsList aria-label="Badge collection filters">
              <TabsTrigger value="all">
                All badges <Badge variant="secondary">{journey.length}</Badge>
              </TabsTrigger>
              <TabsTrigger value="earned">
                Earned <Badge variant="secondary">{earnedBadges.length}</Badge>
              </TabsTrigger>
              <TabsTrigger value="up-next">
                Up next{" "}
                <Badge variant="secondary">{upcomingBadges.length}</Badge>
              </TabsTrigger>
            </TabsList>

            <TabsContent value={badgeCollectionTab} className="mt-5">
              {visibleBadges.length > 0 ? (
                <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-6">
                  {visibleBadges.map((step) => {
                    const isCurrent =
                      !step.is_earned &&
                      currentJourneyIndex ===
                        journey.findIndex((item) => item.id === step.id)
                    const Icon = step.is_earned
                      ? Check
                      : isCurrent
                        ? UsersRound
                        : step.id === journey[journey.length - 1]?.id
                          ? Mountain
                          : Flag
                    const badgeColor = step.artwork_url
                      ? artworkColors[step.id]
                      : undefined
                    const frameColor = badgeColor
                      ? `color-mix(in srgb, ${badgeColor} ${step.is_earned ? "82%" : isCurrent ? "62%" : "28%"}, #ffffff)`
                      : step.is_earned || isCurrent
                        ? "var(--primary)"
                        : "#a3a3a3"

                    return (
                      <li
                        key={step.id}
                        className={`relative flex min-w-0 flex-col items-center rounded-xl border p-5 text-center transition-colors ${
                          isCurrent
                            ? "border-primary/25 bg-accent/40"
                            : "border-border bg-card"
                        }`}
                      >
                        {!step.is_earned && (
                          <Badge
                            variant={isCurrent ? "outline" : "secondary"}
                            className="absolute top-3 right-3 text-[10px] uppercase"
                          >
                            {isCurrent ? "Up next" : "Locked"}
                          </Badge>
                        )}
                        <div className="relative mt-5 grid size-28 place-items-center">
                          <svg
                            aria-hidden="true"
                            viewBox="0 0 100 112"
                            className="absolute inset-0 size-full"
                          >
                            <polygon
                              points="50,3 95,29 95,81 50,109 5,81 5,29"
                              fill={step.is_earned ? "#fffaf3" : "#fafafa"}
                              stroke={frameColor}
                              strokeWidth="1.5"
                            />
                            <polygon
                              points="50,13 85,34 85,76 50,98 15,76 15,34"
                              fill={
                                badgeColor
                                  ? `color-mix(in srgb, ${badgeColor} ${step.is_earned ? "16%" : "8%"}, #ffffff)`
                                  : step.is_earned
                                    ? "#fff0dd"
                                    : "#f1f1f1"
                              }
                              stroke={frameColor}
                              strokeWidth="1"
                            />
                          </svg>
                          {step.artwork_url ? (
                            <Image
                              src={step.artwork_url}
                              alt=""
                              width={68}
                              height={68}
                              unoptimized
                              onLoad={() => {
                                void getArtworkColor(step.artwork_url!).then(
                                  (color) => {
                                    if (color) {
                                      setArtworkColors((current) => ({
                                        ...current,
                                        [step.id]: color,
                                      }))
                                    }
                                  }
                                )
                              }}
                              className={`relative z-10 size-16 object-contain ${
                                step.is_earned || isCurrent
                                  ? ""
                                  : "opacity-55 grayscale"
                              }`}
                            />
                          ) : (
                            <Icon
                              aria-hidden="true"
                              className={`relative z-10 size-8 ${
                                step.is_earned || isCurrent
                                  ? "text-foreground"
                                  : "text-muted-foreground"
                              }`}
                            />
                          )}
                          <span
                            aria-hidden="true"
                            className="absolute bottom-1 z-20 size-2 rotate-45 border border-white bg-primary"
                          />
                        </div>
                        <h3 className="mt-3 font-semibold">{step.name}</h3>
                        <p className="mt-1 min-h-10 text-sm text-muted-foreground">
                          {step.description ||
                            `${Number(step.threshold_hours).toLocaleString()} volunteer hours`}
                        </p>
                        {step.is_earned ? (
                          <span className="mt-3 inline-flex items-center gap-1.5 text-sm font-medium text-emerald-700">
                            <Check aria-hidden="true" className="size-4" />
                            Earned
                          </span>
                        ) : isCurrent && step.remaining_hours === 0 ? (
                          <span className="mt-3 text-sm font-medium text-secondary-foreground">
                            {step.award_method === "MANUAL"
                              ? "Ready for review"
                              : "Award processing"}
                          </span>
                        ) : (
                          <span className="mt-3 text-sm text-muted-foreground">
                            {isCurrent
                              ? `${Number(step.remaining_hours).toLocaleString()} hours to go`
                              : "Keep going"}
                          </span>
                        )}
                      </li>
                    )
                  })}
                </ul>
              ) : (
                <p className="rounded-xl border border-dashed p-8 text-center text-sm text-muted-foreground">
                  {badgeCollectionTab === "earned"
                    ? "Your earned badges will appear here."
                    : badgeCollectionTab === "up-next"
                      ? "You’ve earned every active badge. Keep volunteering for the next milestone."
                      : "Badge milestones will appear here when configured for volunteer hours."}
                </p>
              )}
            </TabsContent>
          </Tabs>
        </div>
      </section>

      <section className="space-y-3" aria-labelledby="activity-heading">
        <div>
          <h2 id="activity-heading" className="text-lg font-semibold">
            Recent activity
          </h2>
          <p className="text-sm text-muted-foreground">
            See hours confirmed for your event participation.
          </p>
        </div>
        {data.entries.length > 0 ? (
          <ul className="divide-y rounded-xl border px-4">
            {data.entries.map((entry) => (
              <li
                key={`${entry.event_id}-${entry.status}`}
                className="flex flex-wrap items-center justify-between gap-3 py-4"
              >
                <div className="min-w-0">
                  <p className="font-medium">{entry.event_title}</p>
                  <p className="text-sm text-muted-foreground">
                    {entry.source === "EVENT_CREDIT"
                      ? "Event volunteer-hour credit"
                      : entry.source === "MANUAL"
                        ? "Coordinator entered volunteer hours"
                        : "Check-in and check-out"}
                  </p>
                </div>
                <div className="flex items-center gap-3">
                  <StatusBadge>
                    {entry.status === "VERIFIED"
                      ? "Verified"
                      : entry.status === "PENDING"
                        ? "In review"
                        : "Needs follow-up"}
                  </StatusBadge>
                  <span className="min-w-20 text-right font-medium">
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
    </main>
  )
}

function CoordinatorHourTotals({
  coordinator,
  combined,
}: {
  coordinator?: number
  combined: number
}) {
  if (coordinator === undefined) return null
  return (
    <dl className="grid gap-4 rounded-lg bg-muted/50 p-4 sm:grid-cols-2">
      <div>
        <dt className="text-sm text-muted-foreground">
          Verified coordinator hours
        </dt>
        <dd className="text-xl font-semibold">
          {Number(coordinator).toLocaleString()}
        </dd>
      </div>
      <div>
        <dt className="text-sm text-muted-foreground">
          Combined verified hours
        </dt>
        <dd className="text-xl font-semibold">
          {Number(combined).toLocaleString()}
        </dd>
      </div>
    </dl>
  )
}
