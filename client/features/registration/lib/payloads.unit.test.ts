import { describe, expect, it } from "vitest"
import { initialDraft } from "../data/registration-options"
import type { PersonalProfile } from "../types/api"
import { organizationPayload, personalPayload, profileDraft } from "./payloads"

describe("registration payloads", () => {
  it("uses canonical geography and keeps account identity out of portfolio writes", () => {
    const draft = {
      ...initialDraft,
      firstName: "  Pema  ",
      middleName: "  ",
      gender: "Female",
      phone: "17 123 456",
      country: "bhutan",
      countryCode: "BT",
      dzongkhag: "district",
      gewog: "block",
      chiwog: "village",
    }
    expect(personalPayload(draft)).toMatchObject({
      gender: "FEMALE",
      phone: "+97517123456",
      country_id: "bhutan",
      location_id: "village",
    })
    expect(personalPayload(draft)).not.toHaveProperty("first_name")
    expect(personalPayload({ ...draft, chiwog: "" }).location_id).toBe("block")
  })

  it("omits Bhutan location IDs for another country", () => {
    const draft = {
      ...initialDraft,
      country: "india",
      countryCode: "IN",
      dzongkhag: "stale-district",
    }
    expect(personalPayload(draft).location_id).toBeNull()
    expect(organizationPayload(draft).location_id).toBeNull()
  })

  it("normalizes optional organization values and attachment identity", () => {
    const draft = {
      ...initialDraft,
      organizationName: "  Youth Club  ",
      registrationStatus: "REGISTERED",
      organizationLogoFileId: "logo-file",
      organizationEmail: "  ",
      organizationPhone: "",
    }
    expect(organizationPayload(draft, "uploaded-file")).toMatchObject({
      organization_name: "Youth Club",
      logo_file_id: "logo-file",
      email: null,
      phone: null,
      registration_certificate_file_id: "uploaded-file",
    })
  })

  it("restores saved profile values without inventing missing details", () => {
    const profile = {
      first_name: "Pema",
      middle_name: null,
      gender: "FEMALE",
      phone: "+14165550123",
    } as PersonalProfile
    expect(profileDraft(profile)).toMatchObject({
      firstName: "Pema",
      middleName: "",
      gender: "Female",
      phoneCountry: "CA",
      lastName: "",
    })
  })
})
