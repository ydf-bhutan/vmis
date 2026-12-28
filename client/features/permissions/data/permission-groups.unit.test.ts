import { describe, expect, it } from "vitest"
import type { Permission } from "../types/permission"
import { getPermissionGroups } from "./permission-groups"

function permission(
  code: string,
  category: string,
  sort_order: number,
  overrides: Partial<Permission> = {}
): Permission {
  return {
    id: code,
    code,
    name: code,
    description: `About ${code}`,
    category,
    module: "",
    is_active: true,
    updated_at: "",
    created_at: "",
    sort_order,
    ...overrides,
  }
}

describe("getPermissionGroups", () => {
  it("keeps the order the API defines and drops inactive permissions", () => {
    const groups = getPermissionGroups([
      permission("events.view", "Events", 3),
      permission("accounts.delete", "Volunteers", 2),
      permission("accounts.view", "Volunteers", 1),
      permission("old", "Volunteers", 0, { is_active: false }),
    ])
    expect(
      groups.map((group) => [
        group.title,
        group.permissions.map(({ code }) => code),
      ])
    ).toEqual([
      ["Volunteers", ["accounts.view", "accounts.delete"]],
      ["Events", ["events.view"]],
    ])
  })

  it("hides a description that only repeats the name", () => {
    const [group] = getPermissionGroups([
      permission("a", "Events", 0, { description: "a" }),
    ])
    expect(group.permissions[0].description).toBeUndefined()
  })
})
