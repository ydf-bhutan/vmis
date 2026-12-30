import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"
import { initialDraft } from "../data/registration-options"
import type { RegistrationOptions } from "../types/api"
import {
  consentRequired,
  validateAccount,
  validateGeography,
  validateStep,
} from "./validation"

const id = "11111111-1111-4111-8111-111111111111"
const policy: RegistrationOptions = {
  consent_policy: "UNDER_AGE",
  consent_age_threshold: 18,
  allow_public_registration: true,
  allow_independent_volunteers: true,
  membership_requires_verification: false,
  coordinator_documents_required: false,
  coordinator_email_verification_required: false,
  area_can_review_organizations: false,
}

beforeEach(() => {
  vi.useFakeTimers()
  vi.setSystemTime(new Date("2026-10-22T18:00:00Z"))
})
afterEach(() => vi.useRealTimers())

describe("registration validation", () => {
  it("uses the Bhutan business date at the consent age boundary", () => {
    expect(consentRequired(policy, "2008-10-23")).toBe(false)
    expect(consentRequired(policy, "2008-10-24")).toBe(true)
    expect(consentRequired(policy, "")).toBe(true)
    expect(consentRequired({ ...policy, consent_policy: "NONE" }, "")).toBe(
      false
    )
    expect(
      consentRequired({ ...policy, consent_policy: "ALL" }, "2000-01-01")
    ).toBe(true)
  })

  it("enforces volunteer age limits at the first step", () => {
    const draft = {
      ...initialDraft,
      firstName: "Test",
      gender: "Other",
      phone: "+97517123456",
      dateOfBirth: "2018-10-24",
    }
    expect(validateStep(0, draft, null, false, false).dateOfBirth).toContain(
      "8–24"
    )
    expect(
      validateStep(
        0,
        { ...draft, dateOfBirth: "2001-10-23" },
        null,
        false,
        false
      ).dateOfBirth
    ).toContain("8–24")
    expect(
      validateStep(
        0,
        { ...draft, dateOfBirth: "2018-10-23" },
        null,
        false,
        false
      ).dateOfBirth
    ).toBeUndefined()
  })

  it("requires Bhutan hierarchy and rejects orphaned child locations", () => {
    expect(
      validateGeography({ ...initialDraft, country: id, countryCode: "BT" })
    ).toHaveProperty("dzongkhag")
    expect(
      validateGeography({
        ...initialDraft,
        country: id,
        countryCode: "IN",
        chiwog: id,
      })
    ).toHaveProperty("chiwog")
    expect(
      validateGeography({ ...initialDraft, country: id, countryCode: "IN" })
    ).toEqual({})
  })

  it("requires a consent document only when policy says it is required", () => {
    const draft = initialDraft
    expect(validateStep(2, draft, null, false, true).consent).toBeDefined()
    expect(validateStep(2, draft, null, false, false).consent).toBeUndefined()
  })

  it("requires new-account credentials and generates the username", () => {
    const draft = {
      ...initialDraft,
      email: "test@example.com",
      password: "short",
    }
    expect(validateAccount(draft)).not.toHaveProperty("username")
    expect(validateAccount(draft)).toHaveProperty("confirmPassword")
    expect(validateAccount(draft)).toHaveProperty("firstName")
    expect(validateAccount(draft)).toHaveProperty("password")
  })
})
