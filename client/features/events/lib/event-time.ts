export const DEFAULT_EVENT_TIME_ZONE = "Asia/Thimphu"

const intlWithTimeZones = Intl as typeof Intl & {
  supportedValuesOf?: (key: "timeZone") => string[]
}

export const EVENT_TIME_ZONES = [
  ...new Set([
    DEFAULT_EVENT_TIME_ZONE,
    "UTC",
    ...(intlWithTimeZones.supportedValuesOf?.("timeZone") ?? [
      "Asia/Bangkok",
      "Asia/Kolkata",
      "Asia/Kathmandu",
      "Asia/Singapore",
      "Europe/London",
      "America/New_York",
      "America/Los_Angeles",
      "Australia/Sydney",
    ]),
  ]),
].sort((left, right) => {
  if (left === DEFAULT_EVENT_TIME_ZONE) return -1
  if (right === DEFAULT_EVENT_TIME_ZONE) return 1
  return left.localeCompare(right)
})

type DateTimeParts = {
  year: number
  month: number
  day: number
  hour: number
  minute: number
  second: number
}

function partsAt(value: Date, timeZone: string): DateTimeParts {
  const parts = new Intl.DateTimeFormat("en", {
    timeZone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hourCycle: "h23",
  }).formatToParts(value)
  const values = Object.fromEntries(
    parts.map((part) => [part.type, Number(part.value)])
  )
  return {
    year: values.year,
    month: values.month,
    day: values.day,
    hour: values.hour,
    minute: values.minute,
    second: values.second,
  }
}

function partsMatch(left: DateTimeParts, right: DateTimeParts) {
  return (
    left.year === right.year &&
    left.month === right.month &&
    left.day === right.day &&
    left.hour === right.hour &&
    left.minute === right.minute &&
    left.second === right.second
  )
}

function pad(value: number) {
  return String(value).padStart(2, "0")
}

export function dateTimeInputInZone(value: string | null, timeZone: string) {
  if (!value) return ""
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return ""
  const parts = partsAt(date, timeZone)
  return `${parts.year}-${pad(parts.month)}-${pad(parts.day)}T${pad(parts.hour)}:${pad(parts.minute)}`
}

export function localDateTimeToIso(value: string, timeZone: string) {
  const match = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})$/.exec(value)
  if (!match) throw new Error("Enter a complete event date and time.")
  const desired: DateTimeParts = {
    year: Number(match[1]),
    month: Number(match[2]),
    day: Number(match[3]),
    hour: Number(match[4]),
    minute: Number(match[5]),
    second: 0,
  }
  const wallTime = Date.UTC(
    desired.year,
    desired.month - 1,
    desired.day,
    desired.hour,
    desired.minute
  )
  const offsets = new Set<number>()
  for (let hours = -36; hours <= 36; hours += 6) {
    const sample = new Date(wallTime + hours * 60 * 60 * 1000)
    const parts = partsAt(sample, timeZone)
    const represented = Date.UTC(
      parts.year,
      parts.month - 1,
      parts.day,
      parts.hour,
      parts.minute,
      parts.second
    )
    offsets.add(represented - sample.getTime())
  }
  const candidates = [...offsets]
    .map((offset) => new Date(wallTime - offset))
    .filter((candidate) => partsMatch(partsAt(candidate, timeZone), desired))
    .sort((left, right) => left.getTime() - right.getTime())
  if (!candidates.length)
    throw new Error(
      "That local time does not exist in the selected time zone because the clocks change. Choose another time."
    )
  // During a fall-back clock change, choose the earlier occurrence consistently.
  const selected = candidates[0]
  const local = partsAt(selected, timeZone)
  const localAsUtc = Date.UTC(
    local.year,
    local.month - 1,
    local.day,
    local.hour,
    local.minute,
    local.second
  )
  const offsetMinutes = (localAsUtc - selected.getTime()) / 60_000
  const sign = offsetMinutes < 0 ? "-" : "+"
  const offset = Math.abs(offsetMinutes)
  return `${value}:00${sign}${pad(Math.floor(offset / 60))}:${pad(offset % 60)}`
}

export function formatEventDate(
  value: string | null,
  timeZone: string,
  options: Intl.DateTimeFormatOptions = {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
    timeZoneName: "short",
  }
) {
  if (!value) return "Not scheduled"
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return "Not scheduled"
  return new Intl.DateTimeFormat(undefined, {
    ...options,
    timeZone,
  }).format(date)
}

export function eventDateParts(value: string | null, timeZone: string) {
  if (!value) return { month: "TBA", day: "—" }
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return { month: "TBA", day: "—" }
  return {
    month: new Intl.DateTimeFormat(undefined, {
      month: "short",
      timeZone,
    }).format(date),
    day: new Intl.DateTimeFormat(undefined, {
      day: "2-digit",
      timeZone,
    }).format(date),
  }
}

export function eventDateKey(value: string, timeZone: string) {
  const parts = partsAt(new Date(value), timeZone)
  return `${parts.year}-${pad(parts.month)}-${pad(parts.day)}`
}
