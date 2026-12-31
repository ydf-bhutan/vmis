import Link from "next/link"
import { Award, Flame } from "lucide-react"
import { buttonVariants } from "@/components/ui/button"
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip"
import type { ServiceHoursOverview } from "../api"
import { getBadgeJourney } from "../badge-journey"
import { getServiceMomentum, MOMENTUM_WINDOW_DAYS } from "../service-momentum"
import { ProgressRing } from "./progress-ring"

function formatHours(value: number) {
  return value.toLocaleString(undefined, { maximumFractionDigits: 1 })
}

export function ServiceProgressLink({
  data,
  current,
}: {
  data?: ServiceHoursOverview
  current: boolean
}) {
  const journey = data ? getBadgeJourney(data) : []
  const nextBadge = journey.find((badge) => !badge.is_earned)
  const allEarned = journey.length > 0 && !nextBadge
  const progress = nextBadge
    ? Math.min(100, Math.max(0, Number(nextBadge.progress_percent)))
    : allEarned
      ? 100
      : 0
  const totalHours = data
    ? formatHours(Number(data.combined_hours ?? data.verified_hours))
    : undefined
  const pendingHours = Number(data?.pending_hours ?? 0)
  const coordinatorHours = Number(data?.coordinator_hours ?? 0)
  const remainingHours = nextBadge
    ? Math.max(0, Number(nextBadge.remaining_hours))
    : 0
  const momentum = data ? getServiceMomentum(data.entries) : undefined
  const trending = momentum?.isTrending ?? false

  const badgeLine = nextBadge
    ? remainingHours > 0
      ? `${formatHours(remainingHours)} h to ${nextBadge.name}`
      : `Almost at ${nextBadge.name}`
    : allEarned && data?.can_earn !== false
      ? "All badges earned"
      : undefined
  const trendLine = trending
    ? `On a roll: ${formatHours(momentum?.recentHours ?? 0)} h in the last ${MOMENTUM_WINDOW_DAYS} days`
    : undefined

  return (
    <Tooltip>
      <TooltipTrigger
        render={
          <Link
            href="/dashboard/volunteer-progress"
            aria-current={current ? "page" : undefined}
            aria-label={[
              "Service Progress",
              totalHours !== undefined && `${totalHours} hours`,
              badgeLine,
              trendLine,
            ]
              .filter(Boolean)
              .join(", ")}
            className={buttonVariants({
              variant: "ghost",
              className:
                "group/progress gap-1.5 pr-2.5 pl-1 max-lg:w-8 max-lg:px-0 max-lg:pointer-coarse:w-9",
            })}
          />
        }
      >
        <ProgressRing
          value={data ? progress : 0}
          strokeWidth={9}
          className="size-7"
        >
          <span className="grid size-4.5 place-items-center rounded-full bg-primary/10 text-primary-text group-hover/progress:scale-110 motion-safe:transition-transform">
            <Award className="size-3" />
          </span>
          {trending && (
            <span className="absolute -right-1 -bottom-1 grid size-4 place-items-center rounded-full bg-background shadow-xs ring-1 ring-border motion-safe:animate-in motion-safe:duration-500 motion-safe:zoom-in-50">
              <Flame className="size-3 fill-primary text-primary-button" />
            </span>
          )}
        </ProgressRing>
        {totalHours !== undefined && (
          <span className="hidden items-baseline gap-0.5 lg:flex">
            <span className="text-sm font-semibold tabular-nums">
              {totalHours}
            </span>
            <span className="text-xs text-muted-foreground">h</span>
          </span>
        )}
      </TooltipTrigger>
      <TooltipContent
        role="tooltip"
        side="bottom"
        className="max-w-64 flex-col items-start gap-0.5"
      >
        <span className="font-medium">
          {totalHours === undefined
            ? "View service progress"
            : `${totalHours} h of service`}
          {pendingHours > 0 && ` · ${formatHours(pendingHours)} h pending`}
        </span>
        {trendLine && (
          <span className="flex items-center gap-1">
            <Flame aria-hidden="true" className="size-3" />
            {trendLine}
          </span>
        )}
        {badgeLine && <span className="opacity-80">{badgeLine}</span>}
        {nextBadge && coordinatorHours > 0 && (
          <span className="opacity-80">
            Badges count verified volunteer hours only
          </span>
        )}
      </TooltipContent>
    </Tooltip>
  )
}
