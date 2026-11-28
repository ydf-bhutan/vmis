import { describe, expect, it } from "vitest"
import { hasPermissions } from "./authorization"

describe("hasPermissions", () => {
  it("requires every permission by default", () => {
    expect(hasPermissions(["users.read"], ["users.read", "users.update"])).toBe(
      false
    )
    expect(
      hasPermissions(
        ["users.read", "users.update"],
        ["users.read", "users.update"]
      )
    ).toBe(true)
  })

  it("accepts any matching permission when requested", () => {
    expect(
      hasPermissions(
        new Set(["users.read"]),
        ["users.read", "users.update"],
        "any"
      )
    ).toBe(true)
    expect(
      hasPermissions(
        new Set(["roles.read"]),
        ["users.read", "users.update"],
        "any"
      )
    ).toBe(false)
  })

  it("never grants access for an empty requirement", () => {
    expect(hasPermissions(["users.read"], [])).toBe(false)
    expect(hasPermissions(["users.read"], [], "any")).toBe(false)
  })

  it("does not treat a similarly named permission as a grant", () => {
    expect(hasPermissions(["users.read"], "users.update")).toBe(false)
  })
})
