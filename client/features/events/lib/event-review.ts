/** Someone else reviews an event, unless its owner could publish it directly. */
export function canReviewEvent(
  event: { created_by_user_id: string },
  userId: string | undefined,
  can: (permission: "events.approve" | "events.manage_all") => boolean
) {
  return (
    can("events.approve") &&
    (event.created_by_user_id !== userId || can("events.manage_all"))
  )
}
