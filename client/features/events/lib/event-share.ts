import type { EventRecord } from "@/features/events/api/events-api"

type ShareableEvent = Pick<
  EventRecord,
  | "id"
  | "visibility_scope"
  | "status"
  | "published_at"
  | "cancelled_at"
  | "archived_at"
  | "completed_at"
  | "start_at"
  | "end_at"
  | "registration_closes_at"
>

export function publicEventPath(id: string) {
  return `/events/${encodeURIComponent(id)}`
}

export function eventSharePath(event: ShareableEvent, now = Date.now()) {
  const isPublic =
    event.visibility_scope === "ALL_VOLUNTEERS" &&
    event.status === "OPEN" &&
    Boolean(event.start_at && event.registration_closes_at) &&
    !event.cancelled_at &&
    !event.archived_at &&
    !event.completed_at &&
    Boolean(event.published_at && Date.parse(event.published_at) <= now) &&
    Boolean(event.end_at && Date.parse(event.end_at) > now)

  return isPublic
    ? publicEventPath(event.id)
    : `/dashboard/volunteer-events/${encodeURIComponent(event.id)}`
}
