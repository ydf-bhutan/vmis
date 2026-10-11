export function formatAnnouncementDate(
  value: string | null | undefined,
  includeTime = false
) {
  if (!value) return "—"
  return new Intl.DateTimeFormat("en-GB", {
    timeZone: "Asia/Thimphu",
    day: "numeric",
    month: "short",
    year: "numeric",
    ...(includeTime
      ? { hour: "2-digit", minute: "2-digit", hourCycle: "h23" as const }
      : {}),
  }).format(new Date(value))
}
