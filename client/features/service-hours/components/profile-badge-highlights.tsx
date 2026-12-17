import Link from "next/link"
import { ArrowRight } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader } from "@/components/ui/card"
import { StatusBadge } from "@/components/ui/status-badge"
import type { ServiceHoursOverview } from "../api"
import type { getBadgeJourney } from "../badge-journey"
import { BadgeMedallion } from "./badge-medallion"
import { DotPattern } from "./dot-pattern"

type JourneyStep = ReturnType<typeof getBadgeJourney>[number]

export function ProfileBadgeHighlights({
  badges,
  nextBadge,
}: {
  badges: ServiceHoursOverview["badges"]
  nextBadge?: JourneyStep
}) {
  const earned = [...badges].sort(
    (first, second) => second.threshold_hours - first.threshold_hours
  )
  const highest = earned[0]
  const featured = highest ?? nextBadge
  if (!featured) return null

  const otherBadges = earned.slice(1, 3)
  const remaining = Number(nextBadge?.remaining_hours ?? 0)
  const nextDetail =
    remaining > 0
      ? `${remaining.toLocaleString(undefined, { maximumFractionDigits: 1 })} volunteer hours to go`
      : nextBadge?.award_method === "MANUAL"
        ? "Ready for badge review"
        : "Badge award pending"

  return (
    <Card role="region" aria-label="Volunteer badges">
      <CardHeader className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold">Volunteer badges</h2>
          <p className="text-sm text-muted-foreground">
            {earned.length} {earned.length === 1 ? "badge" : "badges"} earned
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
      <CardContent className="space-y-4">
        <div className="overflow-hidden rounded-xl border">
          <div className="relative grid place-items-center border-b bg-muted/40 p-4">
            <DotPattern />
            <BadgeMedallion
              eager
              source={featured.artwork_url}
              previewName={featured.name}
              reveal={
                highest
                  ? 1
                  : 0.15 +
                    0.85 * (Number(nextBadge?.progress_percent ?? 0) / 100)
              }
              className="relative size-24 ring-4 ring-card sm:size-28"
            />
          </div>
          <div className="mx-auto max-w-xl min-w-0 space-y-2 p-4 text-center sm:p-5">
            <StatusBadge>{highest ? "Earned" : "Next badge"}</StatusBadge>
            <h3 className="text-lg font-semibold wrap-anywhere">
              {featured.name}
            </h3>
            {featured.description && (
              <p className="wrap-anywhere text-muted-foreground">
                {featured.description}
              </p>
            )}
            {!highest && (
              <p className="text-sm text-muted-foreground">{nextDetail}</p>
            )}
            {highest && nextBadge && (
              <p className="text-sm wrap-anywhere text-muted-foreground">
                <span className="font-medium text-foreground">Next badge</span>{" "}
                {nextBadge.name} · {nextDetail}
              </p>
            )}
          </div>
        </div>
        {otherBadges.length > 0 && (
          <ul
            aria-label="Other earned badges"
            className="grid gap-x-5 gap-y-3 sm:grid-cols-2"
          >
            {otherBadges.map((badge) => (
              <li key={badge.id} className="flex min-w-0 items-center gap-3">
                <BadgeMedallion
                  source={badge.artwork_url}
                  previewName={badge.name}
                  className="size-12"
                />
                <span className="font-medium wrap-anywhere">{badge.name}</span>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  )
}
