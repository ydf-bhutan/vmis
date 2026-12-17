import type { ServiceHoursOverview } from "./api"

export function getBadgeJourney(data: ServiceHoursOverview) {
  const verifiedHours = Number(data.verified_hours)

  return (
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
}
