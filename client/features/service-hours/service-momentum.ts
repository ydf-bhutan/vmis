import type { ServiceHourEntry } from "./api"

const DAY_MS = 24 * 60 * 60 * 1000
export const MOMENTUM_WINDOW_DAYS = 30

export type ServiceMomentum = {
  recentHours: number
  previousHours: number
  isTrending: boolean
}

function entryTime(entry: ServiceHourEntry) {
  const value = entry.event_end_at ?? entry.event_start_at ?? entry.submitted_at
  const time = Date.parse(value)
  return Number.isNaN(time) ? undefined : time
}

/**
 * Verified volunteer hours in the last 30 days compared with the 30 days
 * before. "Trending" requires real recent service that is holding steady or
 * growing, so the flame never appears for inactive volunteers.
 */
export function getServiceMomentum(
  entries: ServiceHourEntry[],
  now = Date.now()
): ServiceMomentum {
  const windowMs = MOMENTUM_WINDOW_DAYS * DAY_MS
  let recentHours = 0
  let previousHours = 0

  for (const entry of entries) {
    if (entry.status !== "VERIFIED") continue
    const time = entryTime(entry)
    if (time === undefined || time > now) continue
    const age = now - time
    const hours = Number(entry.hours) || 0
    if (age < windowMs) recentHours += hours
    else if (age < 2 * windowMs) previousHours += hours
  }

  return {
    recentHours,
    previousHours,
    isTrending: recentHours > 0 && recentHours >= previousHours,
  }
}
