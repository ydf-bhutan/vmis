import type { CSSProperties } from "react"
import { Check, Lock } from "lucide-react"
import { Card, CardContent, CardHeader } from "@/components/ui/card"
import { cn } from "@/lib/utils"
import type { getBadgeJourney } from "../badge-journey"
import { BadgeMedallion } from "./badge-medallion"
import { ProgressRing } from "./progress-ring"

type JourneyStep = ReturnType<typeof getBadgeJourney>[number]

function formatHours(value: number) {
  return value.toLocaleString(undefined, { maximumFractionDigits: 1 })
}

/** Share (0–1) of the path between two thresholds that the volunteer has covered. */
function segmentFill(hours: number, from: number, to: number) {
  if (to <= from) return hours >= to ? 1 : 0
  return Math.min(1, Math.max(0, (hours - from) / (to - from)))
}

/** "Level 1: Active Y-VIA" → level "Level 1", title "Active Y-VIA". */
function splitLevelName(name: string) {
  const match = /^(level\s+\d+)\s*[:\-–]\s*(.+)$/i.exec(name.trim())
  return match
    ? { level: match[1], title: match[2] }
    : { level: undefined, title: name }
}

function stepStatus(step: JourneyStep, isNext: boolean) {
  if (step.is_earned) return "Earned"
  if (Number(step.remaining_hours) === 0)
    return step.award_method === "MANUAL" ? "Ready for review" : "Award pending"
  if (isNext) return `${formatHours(Number(step.remaining_hours))} h to go`
  return "Locked"
}

/**
 * Milestones as one journey: earned badges in full colour, the next badge with
 * its own progress ring, later badges desaturated and locked. The connecting
 * track fills with verified volunteer hours. Vertical on small screens.
 */
export function BadgeJourneyPath({
  journey,
  nextBadge,
  verifiedHours,
}: {
  journey: JourneyStep[]
  nextBadge: JourneyStep | undefined
  verifiedHours: number
}) {
  const earnedCount = journey.filter((step) => step.is_earned).length

  return (
    <section aria-labelledby="milestones-heading">
      <Card>
        <CardHeader className="flex flex-wrap items-baseline justify-between gap-2">
          <h2 id="milestones-heading" className="text-base font-semibold">
            Badge journey
          </h2>
          {journey.length > 0 && (
            <p className="text-sm text-muted-foreground tabular-nums">
              {earnedCount} of {journey.length} badges earned
            </p>
          )}
        </CardHeader>
        <CardContent>
          {journey.length === 0 ? (
            <p className="text-muted-foreground">No milestones to show.</p>
          ) : (
            <div className="lg:-mx-2 lg:overflow-x-auto lg:px-2 lg:pt-2 lg:pb-1">
              <ol className="flex flex-col lg:flex-row">
                {journey.map((step, index) => {
                  const isNext = step.id === nextBadge?.id
                  const following = journey[index + 1]
                  const progress = Math.min(
                    100,
                    Math.max(0, Number(step.progress_percent))
                  )
                  const status = stepStatus(step, isNext)
                  const locked = !step.is_earned && !isNext
                  const { level, title } = splitLevelName(step.name)
                  const fill = following
                    ? segmentFill(
                        verifiedHours,
                        Number(step.threshold_hours),
                        Number(following.threshold_hours)
                      )
                    : 0

                  return (
                    <li
                      key={step.id}
                      aria-current={isNext ? "step" : undefined}
                      className="relative flex gap-4 pb-6 last:pb-0 lg:min-w-40 lg:flex-1 lg:flex-col lg:items-center lg:gap-3 lg:pb-0 lg:text-center"
                    >
                      {following && (
                        <span
                          aria-hidden="true"
                          className="absolute top-8 left-[calc(2rem-0.1875rem)] h-full w-1.5 overflow-hidden rounded-full bg-border lg:top-[calc(2.5rem-0.1875rem)] lg:left-1/2 lg:h-1.5 lg:w-full"
                          style={
                            { "--fill": `${fill * 100}%` } as CSSProperties
                          }
                        >
                          <span className="block h-(--fill) w-full rounded-full bg-primary-button motion-safe:transition-all motion-safe:duration-1000 lg:h-full lg:w-(--fill)" />
                        </span>
                      )}

                      <span className="relative z-10 grid size-16 shrink-0 place-items-center lg:size-20">
                        {isNext ? (
                          <ProgressRing
                            value={progress}
                            strokeWidth={7}
                            className="size-full rounded-full bg-card"
                          >
                            <BadgeMedallion
                              source={step.artwork_url}
                              reveal={0.15 + 0.85 * (progress / 100)}
                              previewName={step.name}
                              className="size-12 lg:size-15"
                              eager
                            />
                          </ProgressRing>
                        ) : (
                          <span
                            className={cn(
                              "grid size-full place-items-center rounded-full bg-card ring-2",
                              step.is_earned
                                ? "ring-primary-button"
                                : "ring-border"
                            )}
                          >
                            <BadgeMedallion
                              source={step.artwork_url}
                              reveal={step.is_earned ? 1 : 0}
                              previewName={locked ? step.name : undefined}
                              className="size-12 lg:size-15"
                              eager
                            />
                          </span>
                        )}
                        {step.is_earned && (
                          <span className="absolute -right-0.5 -bottom-0.5 grid size-6 place-items-center rounded-full bg-primary-button text-primary-button-foreground ring-2 ring-card">
                            <Check aria-hidden="true" className="size-3.5" />
                          </span>
                        )}
                        {locked && (
                          <span className="absolute -right-0.5 -bottom-0.5 grid size-6 place-items-center rounded-full bg-muted text-muted-foreground ring-2 ring-card">
                            <Lock aria-hidden="true" className="size-3" />
                          </span>
                        )}
                      </span>

                      <div className="flex min-w-0 flex-col gap-1.5 pt-1 lg:items-center lg:px-3 lg:pt-0">
                        <div className="min-w-0">
                          {level && (
                            <p className="text-xs font-medium text-muted-foreground">
                              {level}
                            </p>
                          )}
                          <p
                            className={cn(
                              "font-semibold text-balance",
                              locked
                                ? "text-muted-foreground"
                                : "text-foreground"
                            )}
                          >
                            {title}
                          </p>
                        </div>
                        <p className="flex flex-wrap items-center gap-1.5 text-sm lg:justify-center">
                          <span className="rounded-full border px-2 py-0.5 text-xs text-muted-foreground tabular-nums">
                            {formatHours(Number(step.threshold_hours))} h
                          </span>
                          {locked ? (
                            <span className="sr-only">Locked</span>
                          ) : (
                            <span
                              className={cn(
                                "text-xs",
                                isNext
                                  ? "font-medium text-primary-text"
                                  : "text-muted-foreground"
                              )}
                            >
                              {status}
                            </span>
                          )}
                        </p>
                        {step.description && (
                          <p
                            title={step.description}
                            className="line-clamp-2 max-w-56 text-xs text-muted-foreground"
                          >
                            {step.description}
                          </p>
                        )}
                      </div>
                    </li>
                  )
                })}
              </ol>
            </div>
          )}
        </CardContent>
      </Card>
    </section>
  )
}
