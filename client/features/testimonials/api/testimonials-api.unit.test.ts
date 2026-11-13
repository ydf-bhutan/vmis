import { describe, expect, it } from "vitest"
import { nextActions, testimonialParams } from "./testimonials-api"
import type { TestimonialFilters } from "../types/testimonial"

const filters: TestimonialFilters = {
  page: 2,
  search: "100%_done & teamwork",
  status: "PENDING",
  user_type: "VOLUNTEER",
  sort_order: "asc",
  submitted_from: "2026-11-05",
  submitted_to: "2026-11-05",
}

describe("testimonial filters and review actions", () => {
  it("preserves literal search and inclusive Bhutan dates for administrators", () => {
    const params = new URLSearchParams(
      testimonialParams("admin", filters).toString()
    )
    expect(Object.fromEntries(params)).toEqual({
      page: "2",
      page_size: "10",
      search: filters.search,
      status: "PENDING",
      user_type: "VOLUNTEER",
      sort_order: "asc",
      submitted_from: "2026-11-05T00:00:00+06:00",
      submitted_to: "2026-11-05T23:59:59.999999+06:00",
    })
  })

  it("omits administrator filters from personal requests and ALL sentinels", () => {
    expect(
      Object.fromEntries(
        testimonialParams("own", { ...filters, status: "ALL" })
      )
    ).toEqual({
      page: "2",
      page_size: "10",
      search: filters.search,
    })
    const params = testimonialParams("admin", {
      ...filters,
      user_type: "ALL",
      status: "ALL",
      submitted_from: "",
      submitted_to: "",
    })
    expect(params.has("status")).toBe(false)
    expect(params.has("user_type")).toBe(false)
    expect(params.has("submitted_from")).toBe(false)
    expect(params.has("submitted_to")).toBe(false)
  })

  it.each(["admin", "own"] as const)(
    "preserves and trims literal activity filters for %s",
    (mode) => {
      const params = new URLSearchParams(
        testimonialParams(mode, {
          ...filters,
          related_activity: "  Cleanup 100%_done & recycling  ",
        }).toString()
      )
      expect(params.get("related_activity")).toBe(
        "Cleanup 100%_done & recycling"
      )
      expect(
        testimonialParams(mode, { ...filters, related_activity: "  " }).has(
          "related_activity"
        )
      ).toBe(false)
    }
  )

  it.each([
    ["PENDING", ["publish", "reject"]],
    ["PUBLISHED", ["unpublish"]],
    ["REJECTED", ["publish"]],
    ["UNPUBLISHED", ["publish", "reject"]],
    ["WITHDRAWN", []],
  ] as const)("offers valid actions for %s", (status, actions) => {
    expect(nextActions(status)).toEqual(actions)
  })
})
