import { describe, expect, it } from "vitest"
import type { Portfolio } from "../types"
import { missingProfileDetails } from "./profile-completion"

const base = {
  account: { first_name: "Volunteer" },
  profile: {
    nationality_country_id: "country-1",
    date_of_birth: "2001-01-01",
    gender: "Other",
    phone: "+97517123456",
  },
  membership: { status: "ACTIVE" },
} as Portfolio

describe("profile completion", () => {
  it("reports missing personal details and organization setup", () => {
    const missing = missingProfileDetails({
      ...base,
      account: { ...base.account, first_name: "" },
      profile: { ...base.profile!, phone: "" },
      membership: null,
    } as Portfolio)
    expect(missing.map((item) => item.label)).toEqual([
      "name",
      "phone number",
      "organization",
    ])
  })

  it.each(["PENDING", "REVISION_REQUIRED", "ACTIVE"])(
    "accepts a %s membership toward organization completion",
    (status) => {
      const data = { ...base, membership: { status } } as Portfolio
      expect(missingProfileDetails(data)).toEqual([])
    }
  )

  it("uses an explicit organization setup decision over membership status", () => {
    expect(
      missingProfileDetails({
        ...base,
        organization_setup: { complete: false },
      } as Portfolio).map((item) => item.label)
    ).toContain("organization")
    expect(
      missingProfileDetails({
        ...base,
        membership: null,
        organization_setup: { complete: true },
      } as Portfolio)
    ).toEqual([])
  })
})
