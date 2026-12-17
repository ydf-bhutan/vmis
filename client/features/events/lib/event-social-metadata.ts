import type { PublicEventDetail } from "@/features/events/api/public-events-api"
import { publicEventPath } from "@/features/events/lib/event-share"
import { formatEventDate } from "@/features/events/lib/event-time"

export const eventSocialImageSize = { width: 1200, height: 630 }

export function eventSocialImagePath(id: string) {
  return `${publicEventPath(id)}/share-image`
}

export function eventSocialDetails(event: PublicEventDetail) {
  const date = formatEventDate(event.start_at, event.timezone_name, {
    month: "short",
    day: "numeric",
    year: "numeric",
  })
  const location =
    event.participation_format === "VIRTUAL" ? "Online" : event.venue_name
  return location ? `${date} · ${location}` : date
}
