import { describe, expect, it } from "vitest"
import { dateTimeInputInZone, localDateTimeToIso } from "./event-time"

describe("event time zones", () => {
  it("converts Bhutan local schedule times to an explicit offset", () => {
    const instant = localDateTimeToIso("2026-11-01T09:30", "Asia/Thimphu")
    expect(instant).toBe("2026-11-01T09:30:00+06:00")
    expect(dateTimeInputInZone(instant, "Asia/Thimphu")).toBe(
      "2026-11-01T09:30"
    )
  })

  it("rejects wall times skipped by a daylight-saving transition", () => {
    expect(() =>
      localDateTimeToIso("2026-03-08T02:30", "America/New_York")
    ).toThrow("does not exist")
  })

  it("chooses the earlier occurrence of an ambiguous wall time", () => {
    expect(localDateTimeToIso("2026-11-01T01:30", "America/New_York")).toBe(
      "2026-11-01T01:30:00-04:00"
    )
  })
})
