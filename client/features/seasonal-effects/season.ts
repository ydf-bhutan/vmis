export type Season = "winter" | "spring" | "summer" | "autumn"

const BHUTAN_OFFSET_MS = 6 * 60 * 60 * 1000

/** The decorated season on Bhutan's calendar. */
export function decoratedSeason(now: Date): Season {
  const month = new Date(now.getTime() + BHUTAN_OFFSET_MS).getUTCMonth()
  if (month === 11 || month <= 1) return "winter"
  if (month <= 4) return "spring"
  return month >= 8 ? "autumn" : "summer"
}
