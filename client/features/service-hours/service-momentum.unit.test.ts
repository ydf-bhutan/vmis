import { describe, expect, it } from "vitest"
import type { ServiceHourEntry } from "./api"
import { getServiceMomentum } from "./service-momentum"

const NOW = Date.parse("2026-12-18T12:00:00Z")
const DAY = 24 * 60 * 60 * 1000

function entry(
  daysAgo: number,
  hours: number,
  status: ServiceHourEntry["status"] = "VERIFIED"
): ServiceHourEntry {
  const at = new Date(NOW - daysAgo * DAY).toISOString()
  return {
    event_id: `event-${daysAgo}-${hours}`,
    event_title: "Clean-up drive",
    event_start_at: at,
    event_end_at: at,
    hours,
    source: "CHECK_IN_OUT",
    status,
    submitted_at: at,
  }
}

describe("getServiceMomentum", () => {
  it("is not trending without recent verified hours", () => {
    expect(getServiceMomentum([entry(45, 6)], NOW)).toEqual({
      recentHours: 0,
      previousHours: 6,
      isTrending: false,
    })
  })

  it("trends when recent hours hold steady or grow", () => {
    expect(
      getServiceMomentum([entry(3, 4), entry(40, 4)], NOW).isTrending
    ).toBe(true)
  })

  it("does not trend when recent hours drop", () => {
    expect(
      getServiceMomentum([entry(3, 2), entry(40, 5)], NOW).isTrending
    ).toBe(false)
  })

  it("ignores pending, rejected and future entries", () => {
    const momentum = getServiceMomentum(
      [entry(2, 3, "PENDING"), entry(2, 3, "REJECTED"), entry(-2, 3)],
      NOW
    )
    expect(momentum.recentHours).toBe(0)
    expect(momentum.isTrending).toBe(false)
  })
})
