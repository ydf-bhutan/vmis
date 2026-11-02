import { describe, expect, it } from "vitest"
import {
  emptyOrganizationDetails,
  organizationDetailsDraft,
  organizationDetailsErrors,
  organizationDetailsPayload,
} from "./details"

const base = { ...emptyOrganizationDetails, referenceNumber: "" }

describe("Organization / Institution registration details", () => {
  it("omits stale certificate and number when the status no longer requires registration", () => {
    expect(
      organizationDetailsPayload(
        {
          ...base,
          registrationStatus: "EXEMPT",
          registrationExemptionReason: "Government institution",
          referenceNumber: "STALE-001",
        },
        "previous-certificate"
      )
    ).toMatchObject({
      registration_status: "EXEMPT",
      registration_exemption_reason: "Government institution",
      registration_number: null,
      registration_certificate_file_id: null,
    })
  })

  it("requires a deliberate registration declaration and an exemption explanation", () => {
    expect(organizationDetailsErrors(base)).toHaveProperty("registrationStatus")
    expect(
      organizationDetailsErrors({ ...base, registrationStatus: "EXEMPT" })
    ).toHaveProperty("registrationExemptionReason")
    expect(
      organizationDetailsErrors({
        ...base,
        registrationStatus: "EXEMPT",
        registrationExemptionReason: "Government institution",
      })
    ).toEqual({})
  })

  it("rejects unsafe website links and future years", () => {
    const errors = organizationDetailsErrors({
      ...base,
      registrationStatus: "NOT_REGISTERED",
      organizationWebsite: "javascript:alert(1)",
      organizationYearOfEstablishment: String(new Date().getUTCFullYear() + 1),
    })
    expect(errors).toHaveProperty("organizationWebsite")
    expect(errors).toHaveProperty("organizationYearOfEstablishment")
  })

  it("restores values for revision and sends the normalized website for safe retry reconciliation", () => {
    const restored = organizationDetailsDraft({
      year_of_establishment: 2000,
      acronym: "YDF",
      website_url: "https://example.org",
      vision: "Vision",
      mission: "Mission",
      registration_status: "REGISTERED",
    })
    expect(
      organizationDetailsPayload({ ...base, ...restored }, "certificate-id")
    ).toMatchObject({
      year_of_establishment: 2000,
      acronym: "YDF",
      website_url: "https://example.org/",
      vision: "Vision",
      mission: "Mission",
      registration_certificate_file_id: "certificate-id",
    })
  })
})
