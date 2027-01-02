import { describe, expect, it } from "vitest"
import { initialCoordinatorDraft } from "../data/coordinator-options"
import { validateCoordinatorStep } from "./coordinator-validation"

describe("coordinator scope validation", () => {
  it("accepts a listed Organization / Institution without profile geography", () => {
    expect(
      validateCoordinatorStep(
        "scope",
        {
          ...initialCoordinatorDraft,
          organizationId: "10000000-0000-4000-8000-000000000001",
        },
        "cluster",
        false
      )
    ).toEqual({})
  })
  it("requires the target Dzongkhag without requiring an address", () => {
    expect(
      validateCoordinatorStep(
        "scope",
        initialCoordinatorDraft,
        "dzongkhag",
        false
      )
    ).toHaveProperty("dzongkhag")
    expect(
      validateCoordinatorStep(
        "scope",
        {
          ...initialCoordinatorDraft,
          dzongkhag: "10000000-0000-4000-8000-000000000002",
        },
        "dzongkhag",
        false
      )
    ).toEqual({})
  })
  it("still requires an address when requesting an Organization / Institution", () => {
    expect(
      validateCoordinatorStep("scope", initialCoordinatorDraft, "cluster", true)
    ).toHaveProperty("dzongkhag")
  })
})
