import { describe, expect, it } from "vitest"
import { initialDraft } from "@/features/registration/data/registration-options"
import {
  organizationCertificateErrors,
  organizationRequestFieldsSchema,
} from "./organization-details-schema"
import { zodFieldErrors, apiFieldErrors } from "@/lib/api/form-errors"
import { ApiError } from "@/lib/api/http"

const valid = {
  ...initialDraft,
  organizationName: "Synthetic institution",
  organizationType: "10000000-0000-4000-8000-000000000001",
  registrationStatus: "NOT_REGISTERED",
}
describe("Organization / Institution validation", () => {
  it("allows omitted optional contact/profile details and trims the name", () => {
    expect(
      organizationRequestFieldsSchema.parse({
        ...valid,
        organizationName: "  Institution  ",
      }).organizationName
    ).toBe("Institution")
  })
  it("reports every invalid field together, including conditional required fields", () => {
    const result = organizationRequestFieldsSchema.safeParse({
      ...valid,
      organizationName: " ",
      organizationType: "",
      organizationWebsite: "https://user:secret@example.org",
      organizationYearOfEstablishment: "9999",
      registrationStatus: "EXEMPT",
    })
    expect(result.success).toBe(false)
    if (!result.success)
      expect(Object.keys(zodFieldErrors(result.error))).toEqual(
        expect.arrayContaining([
          "organizationName",
          "organizationType",
          "organizationWebsite",
          "organizationYearOfEstablishment",
          "registrationExemptionReason",
        ])
      )
  })
  it("rejects invalid phone countries without throwing", () => {
    const result = organizationRequestFieldsSchema.safeParse({
      ...valid,
      organizationPhone: "123",
      organizationPhoneCountry: "INVALID",
    })
    expect(result.success).toBe(false)
    if (!result.success)
      expect(zodFieldErrors(result.error)).toHaveProperty("organizationPhone")
  })
  it("requires a PDF only for registered records and supports retained certificates", () => {
    expect(organizationCertificateErrors("REGISTERED", null)).toHaveProperty(
      "registrationCertificate"
    )
    expect(
      organizationCertificateErrors("REGISTERED", null, "retained-id")
    ).toEqual({})
    expect(
      organizationCertificateErrors(
        "REGISTERED",
        new File(["text"], "file.txt")
      )
    ).toHaveProperty("registrationCertificate")
    expect(organizationCertificateErrors("EXEMPT", null)).toEqual({})
    expect(organizationCertificateErrors("NOT_REGISTERED", null)).toEqual({})
  })
  it("maps API field errors to controlled input names and retains the first error", () => {
    const error = new ApiError("Invalid", 422, undefined, [
      { loc: ["body", "website_url"], msg: "Value error, Enter a safe link." },
      { loc: ["body", "website_url"], msg: "Second message" },
    ])
    expect(
      apiFieldErrors(error, { website_url: "organizationWebsite" })
    ).toEqual({ organizationWebsite: "Enter a safe link." })
    expect(apiFieldErrors(new Error("Offline"))).toEqual({})
  })
})
