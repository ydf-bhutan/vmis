import Link from "next/link"
import { ArrowRight, Flame } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Card } from "@/components/ui/card"
import { Can } from "@/features/permissions/components/can"
import type { ServiceHoursOverview } from "../api"
import { badgeServiceHours, type getBadgeJourney } from "../badge-journey"
import { getServiceMomentum, MOMENTUM_WINDOW_DAYS } from "../service-momentum"
import { BadgeMedallion } from "./badge-medallion"
import { DotPattern } from "./dot-pattern"
import { ProgressRing } from "./progress-ring"

type JourneyStep = ReturnType<typeof getBadgeJourney>[number]

function formatHours(value: number) {
  return value.toLocaleString(undefined, { maximumFractionDigits: 1 })
}

export function NextMilestoneCard({
  data,
  journey,
  nextBadge,
}: {
  data: ServiceHoursOverview
  journey: JourneyStep[]
  nextBadge: JourneyStep | undefined
}) {
  const verifiedHours = badgeServiceHours(data)
  const momentum = getServiceMomentum(data.entries)
  const featured = nextBadge ?? journey.at(-1)
  const progress = nextBadge
    ? Math.min(100, Math.max(0, Number(nextBadge.progress_percent)))
    : featured
      ? 100
      : 0
  const threshold = Number(nextBadge?.threshold_hours ?? 0)
  const remaining = Math.max(0, Number(nextBadge?.remaining_hours ?? 0))
  const valueText = `${formatHours(verifiedHours)} of ${formatHours(threshold)} verified service hours`

  let detail: string
  if (!featured) detail = "No service-hour milestones are configured yet."
  else if (!nextBadge) detail = "You’ve earned every current milestone badge."
  else if (remaining === 0)
    detail =
      nextBadge.award_method === "MANUAL"
        ? "Threshold reached. Ready for badge review."
        : "Threshold reached. Badge award pending."
  else detail = `${formatHours(remaining)} h to go`

  const ring = (
    <ProgressRing
      value={progress}
      strokeWidth={6}
      className="size-48 rounded-full bg-card sm:size-40"
    >
      {featured && (
        <BadgeMedallion
          key={featured.id}
          source={featured.artwork_url}
          reveal={nextBadge ? 0.15 + 0.85 * (progress / 100) : 1}
          previewName={nextBadge?.name}
          className="size-[84%]"
          eager
        />
      )}
    </ProgressRing>
  )

  return (
    <section aria-labelledby="next-milestone-heading" className="min-w-0">
      <Card className="h-full gap-0 py-0 sm:flex-row">
        <div className="relative flex shrink-0 items-center justify-center border-b bg-muted/40 px-8 py-9 sm:w-60 sm:border-r sm:border-b-0">
          <DotPattern />
          <div className="relative">
            {ring}
            {nextBadge && (
              <span
                role="progressbar"
                aria-labelledby="next-badge-name"
                aria-valuemin={0}
                aria-valuemax={100}
                aria-valuenow={Math.round(progress)}
                aria-valuetext={valueText}
                className="absolute -bottom-2 left-1/2 -translate-x-1/2 rounded-full border bg-card px-2.5 py-0.5 text-xs font-semibold tabular-nums"
              >
                {Math.round(progress)}%
              </span>
            )}
          </div>
        </div>

        <div className="flex min-w-0 flex-1 flex-col justify-center gap-5 p-6">
          <div className="space-y-1">
            <h2
              id="next-milestone-heading"
              className="text-sm font-medium text-muted-foreground"
            >
              {nextBadge ? "Next volunteer badge" : "Volunteer badges"}
            </h2>
            {featured && (
              <p
                id="next-badge-name"
                className="text-xl font-semibold wrap-anywhere"
              >
                {featured.name}
              </p>
            )}
          </div>

          {nextBadge && (
            <p className="tabular-nums">
              <span className="text-4xl font-semibold tracking-tight">
                {formatHours(verifiedHours)}
              </span>
              <span className="ml-1.5 text-muted-foreground">
                / {formatHours(threshold)} h
              </span>
            </p>
          )}

          <div className="space-y-2">
            <p className="text-muted-foreground">{detail}</p>
            {momentum.isTrending && (
              <p className="flex items-center gap-1.5 font-medium text-primary-text">
                <Flame aria-hidden="true" className="size-4 fill-primary" />
                {formatHours(momentum.recentHours)} h in the last{" "}
                {MOMENTUM_WINDOW_DAYS} days
              </p>
            )}
          </div>

          {nextBadge && (
            <Can permission="activities.read">
              <div>
                <Button
                  role="link"
                  nativeButton={false}
                  render={<Link href="/dashboard/volunteer-events" />}
                >
                  Find an activity
                  <ArrowRight aria-hidden="true" data-icon="inline-end" />
                </Button>
              </div>
            </Can>
          )}
        </div>
      </Card>
    </section>
  )
}
