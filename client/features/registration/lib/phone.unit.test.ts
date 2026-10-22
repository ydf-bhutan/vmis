import { describe, expect, it } from "vitest"
import {
  composePhone,
  countryForPhone,
  isValidRegistrationPhone,
  phoneForApi,
  registrationPhoneError,
} from "./phone"
import { initialDraft } from "../data/registration-options"
import { initialCoordinatorDraft } from "../data/coordinator-options"
import {
  validatePersonal,
  validateOrganization,
  validateStep,
} from "./validation"
import { validateCoordinatorStep } from "./coordinator-validation"
import { profileDraft } from "./payloads"

describe("country-aware phone validation", () => {
  it.each([
    ["+97517123456", "BT", true],
    ["77123456", "BT", true],
    ["+97511111111", "BT", false],
    ["+9751712345", "BT", false],
    ["+975171234567", "BT", false],
    ["+919876543210", "IN", true],
    ["+442079460018", "GB", true],
    ["020 7946 0018", "GB", true],
    ["+12025550123", "US", true],
    ["+14165550123", "CA", true],
    ["+14165550123", "US", false],
    ["+12025550123", "CA", false],
    ["+919876543210", "BT", false],
    ["+6512345678", "SG", false],
    ["Call +97517123456", "BT", false],
    ["+97517123456 ext 1", "BT", false],
    ["+975+17123456", "BT", false],
    ["", "BT", false],
  ] as const)("validates %s against %s (%s)", (value, country, valid) => {
    expect(isValidRegistrationPhone(value, country)).toBe(valid)
  })

  it("normalizes national trunk prefixes without reinterpreting them as another country's dial-out code", () => {
    expect(composePhone("020 7946 0018", "GB")).toBe("+442079460018")
    expect(composePhone("011 44 20 7946 0018", "US")).toBe("+1011442079460018")
    expect(phoneForApi("17 123 456")).toBe("+97517123456")
  })

  it("keeps a deliberately selected country within a shared calling code", () => {
    expect(countryForPhone("+14165550123", "US")).toBe("US")
    expect(registrationPhoneError("+14165550123", "US")).toContain(
      "United States (+1)"
    )
    expect(registrationPhoneError("+14165550123", "CA")).toBeUndefined()
  })

  it("preserves country validation through volunteer and coordinator step checks", () => {
    const draft = {
      ...initialDraft,
      phone: "+14165550123",
      phoneCountry: "US" as const,
    }
    expect(validatePersonal(draft).phone).toContain("United States (+1)")
    expect(
      validateStep(0, draft, null, false, false, "new").phone
    ).toBeDefined()
    expect(
      validatePersonal({ ...draft, phoneCountry: "CA" }).phone
    ).toBeUndefined()
    expect(
      validateCoordinatorStep(
        "details",
        { ...initialCoordinatorDraft, phone: draft.phone, phoneCountry: "US" },
        "new",
        "cluster",
        false
      ).phone
    ).toBeDefined()
  })

  it("validates optional organization and required guardian phones using independent selected countries", () => {
    const draft = {
      ...initialDraft,
      organizationPhone: "+14165550123",
      organizationPhoneCountry: "US" as const,
      guardianPhone: "+919876543210",
      guardianPhoneCountry: "BT" as const,
    }
    expect(validateOrganization(draft, true).organizationPhone).toContain(
      "United States (+1)"
    )
    expect(
      validateStep(
        2,
        draft,
        new File(["synthetic"], "consent.pdf"),
        true,
        true,
        "new"
      ).guardianPhone
    ).toContain("Bhutan (+975)")
    expect(
      validateOrganization({ ...draft, organizationPhone: "" }, true)
        .organizationPhone
    ).toBeUndefined()
  })

  it("restores the actual phone country from an existing profile", () => {
    expect(
      profileDraft({ phone: "+14165550123" } as Parameters<
        typeof profileDraft
      >[0]).phoneCountry
    ).toBe("CA")
  })
})
