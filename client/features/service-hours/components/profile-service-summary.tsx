import Link from "next/link"
import { ArrowRight } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader } from "@/components/ui/card"
import { Progress } from "@/components/ui/progress"
import { Separator } from "@/components/ui/separator"
import { StatusBadge } from "@/components/ui/status-badge"
import type { ServiceHoursOverview } from "../api"
import type { getBadgeJourney } from "../badge-journey"
import { BadgeMedallion } from "./badge-medallion"
import { DotPattern } from "./dot-pattern"

type JourneyStep = ReturnType<typeof getBadgeJourney>[number]

function formatHours(value: number | string | undefined) {
  return Number(value ?? 0).toLocaleString(undefined, {
    maximumFractionDigits: 1,
  })
}

/** Profile summary: featured badge, next-badge progress and service hours in one card. */
export function ProfileServiceSummary({
  data,
  nextBadge,
}: {
  data: ServiceHoursOverview
  nextBadge?: JourneyStep
}) {
  const earned = [...data.badges].sort(
    (first, second) => second.threshold_hours - first.threshold_hours
  )
  const highest = earned[0]
  const featured = highest ?? nextBadge
  const earlierBadges = earned.slice(1, 7)
  const progress = Math.min(
    100,
    Math.max(0, Number(nextBadge?.progress_percent ?? 0))
  )
  const remaining = Number(nextBadge?.remaining_hours ?? 0)
  const nextDetail =
    remaining > 0
      ? `${formatHours(remaining)} hours to go`
      : nextBadge?.award_method === "MANUAL"
        ? "Ready for badge review"
        : "Badge award pending"
  const breakdown = [
    { label: "Volunteer participation", value: data.verified_hours },
    ...(data.coordinator_hours === undefined
      ? []
      : [
          {
            label: "Coordinator contributions",
            value: data.coordinator_hours,
          },
        ]),
    { label: "Pending review", value: data.pending_hours },
  ]

  return (
    <Card role="region" aria-labelledby="service-summary-heading">
      <CardHeader className="flex flex-wrap items-start justify-between gap-3">
        <div className="space-y-1">
          <h2 id="service-summary-heading" className="text-base font-semibold">
            Service progress
          </h2>
          <p className="text-sm text-muted-foreground">
            {earned.length > 0
              ? `${earned.length} ${earned.length === 1 ? "badge" : "badges"} earned from your verified service hours.`
              : "Your verified service hours and volunteer badges."}
          </p>
        </div>
        <Button
          role="link"
          nativeButton={false}
          render={<Link href="/dashboard/volunteer-progress" />}
          variant="outline"
          size="sm"
        >
          View progress
          <ArrowRight aria-hidden="true" data-icon="inline-end" />
        </Button>
      </CardHeader>

      <CardContent
        className={
          featured
            ? "grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] lg:gap-8"
            : undefined
        }
      >
        {featured && (
          <section
            aria-label={highest ? "Latest badge" : "Next badge"}
            className="relative flex flex-col items-center gap-5 overflow-hidden rounded-xl bg-muted/50 p-6 text-center sm:flex-row sm:items-center sm:text-left"
          >
            <DotPattern className="mask-[radial-gradient(circle_at_20%_50%,black,transparent_70%)]" />
            <BadgeMedallion
              eager
              source={featured.artwork_url}
              previewName={featured.name}
              reveal={highest ? 1 : 0.15 + 0.85 * (progress / 100)}
              className="relative size-28 bg-card shadow-[0_14px_32px_-16px_var(--primary)] ring-4 ring-card sm:size-32"
            />
            <div className="relative min-w-0 flex-1 space-y-2">
              <StatusBadge>{highest ? "Earned" : "Next badge"}</StatusBadge>
              <h3 className="text-lg font-semibold wrap-anywhere">
                {featured.name}
              </h3>
              {featured.description && (
                <p className="text-sm wrap-anywhere text-muted-foreground">
                  {featured.description}
                </p>
              )}
              {nextBadge && (
                <div className="space-y-2 pt-2">
                  <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1 text-sm">
                    <span className="min-w-0 wrap-anywhere">
                      {highest && (
                        <span className="text-muted-foreground">Next: </span>
                      )}
                      <span className="font-medium">{nextBadge.name}</span>
                    </span>
                    <span className="text-muted-foreground tabular-nums">
                      {nextDetail}
                    </span>
                  </div>
                  <Progress
                    value={progress}
                    aria-label={`Progress towards ${nextBadge.name}`}
                    getAriaValueText={() =>
                      `${Math.round(progress)}% of ${formatHours(nextBadge.threshold_hours)} hours`
                    }
                  />
                </div>
              )}
            </div>
          </section>
        )}

        <div className="flex min-w-0 flex-col justify-center gap-5">
          <dl className="space-y-5">
            <div>
              <dt className="text-sm font-medium text-muted-foreground">
                Total verified service hours
              </dt>
              <dd className="mt-1 text-4xl font-semibold tracking-tight tabular-nums">
                {formatHours(data.combined_hours ?? data.verified_hours)}
                <span className="ml-1.5 text-sm font-normal tracking-normal text-muted-foreground">
                  hours
                </span>
              </dd>
            </div>
            <Separator />
            <div className="grid gap-x-6 gap-y-4 sm:grid-cols-3">
              {breakdown.map(({ label, value }) => (
                <div key={label} className="min-w-0">
                  <dt className="text-sm text-muted-foreground">{label}</dt>
                  <dd className="mt-0.5 text-lg font-semibold tabular-nums">
                    {formatHours(value)}{" "}
                    <span className="text-sm font-normal text-muted-foreground">
                      hours
                    </span>
                  </dd>
                </div>
              ))}
            </div>
          </dl>

          {earlierBadges.length > 0 && (
            <>
              <Separator />
              <div className="space-y-3">
                <h3 className="text-sm font-medium text-muted-foreground">
                  Earlier badges
                </h3>
                <ul className="grid gap-3 sm:grid-cols-2">
                  {earlierBadges.map((badge) => (
                    <li
                      key={badge.id}
                      className="flex min-w-0 items-center gap-3"
                    >
                      <BadgeMedallion
                        source={badge.artwork_url}
                        previewName={badge.name}
                        className="size-11 bg-card ring-1 ring-border"
                      />
                      <span className="text-sm font-medium wrap-anywhere">
                        {badge.name}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
            </>
          )}
        </div>
      </CardContent>
    </Card>
  )
}
