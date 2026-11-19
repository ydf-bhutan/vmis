import { describe, expect, it } from "vitest"
import { initialCoordinatorDraft } from "../data/coordinator-options"
import { coordinatorDraftFields } from "./coordinator-draft-fields"

describe("coordinator draft payload", () => {
  it("preserves application values while excluding profile and credential fields", () => {
    const draft = {
      ...initialCoordinatorDraft,
      designation: "Teacher",
      organizationAffiliationConfirmed: true,
      reason: "Help",
      bio: "Bio",
      address: "Address",
      volunteerTerm: "term",
      motivation: "motivation",
      email: "person@example.test",
      password: "secret",
    }
    const result = coordinatorDraftFields(draft)
    expect(result).toMatchObject({
      designation: "Teacher",
      reason: "Help",
      organizationAffiliationConfirmed: true,
    })
    for (const key of [
      "bio",
      "address",
      "volunteerTerm",
      "motivation",
      "email",
      "password",
      "username",
      "confirmPassword",
    ])
      expect(result).not.toHaveProperty(key)
  })
})
