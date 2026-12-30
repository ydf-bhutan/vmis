import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"
import { PermissionSelector } from "./permission-selector"
import type { PermissionGroup } from "../data/permission-groups"

const groups: PermissionGroup[] = [
  {
    module: "Accounts & Access",
    title: "Accounts & Access",
    permissions: [
      { code: "accounts.view", label: "View user accounts" },
      {
        code: "accounts.delete",
        label: "Delete user accounts",
        description: "Remove user accounts while keeping their history.",
      },
    ],
  },
]

describe("permission choices", () => {
  it("marks sensitive permissions for everyone, including screen readers", () => {
    const [group] = groups
    render(
      <PermissionSelector
        groups={[
          {
            ...group,
            permissions: group.permissions.map((permission) => ({
              ...permission,
              sensitive: permission.code === "accounts.delete",
            })),
          },
        ]}
        value={[]}
        onChange={vi.fn()}
      />
    )
    expect(
      screen.getByRole("checkbox", { name: "Delete user accounts" })
    ).toHaveAccessibleDescription(
      "Sensitive Remove user accounts while keeping their history."
    )
    expect(
      screen.getByRole("checkbox", { name: "View user accounts" })
    ).not.toHaveAccessibleDescription()
  })

  it("toggles one consolidated permission at a time", async () => {
    const change = vi.fn()
    render(
      <PermissionSelector
        groups={groups}
        value={["accounts.view"]}
        onChange={change}
      />
    )
    expect(
      screen.getByRole("checkbox", { name: "View user accounts" })
    ).toBeChecked()
    await userEvent.click(
      screen.getByRole("checkbox", { name: "Delete user accounts" })
    )
    expect(change).toHaveBeenCalledWith(["accounts.view", "accounts.delete"])
  })

  it("clears only displayed search results", async () => {
    const change = vi.fn()
    render(
      <PermissionSelector
        groups={groups}
        value={["accounts.view", "accounts.delete", "reports.view"]}
        onChange={change}
      />
    )
    await userEvent.type(
      screen.getByRole("textbox", { name: "Search permissions" }),
      "delete"
    )
    expect(
      screen.queryByRole("checkbox", { name: "View user accounts" })
    ).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole("button", { name: "Clear results" }))
    expect(change).toHaveBeenCalledWith(["accounts.view", "reports.view"])
  })

  it("does not offer every permission in one click", () => {
    render(<PermissionSelector groups={groups} value={[]} onChange={vi.fn()} />)
    expect(
      screen.queryByRole("button", { name: /^select/i })
    ).not.toBeInTheDocument()
  })

  it("describes each permission", () => {
    render(<PermissionSelector groups={groups} value={[]} onChange={vi.fn()} />)
    expect(
      screen.getByRole("checkbox", { name: "Delete user accounts" })
    ).toHaveAccessibleDescription(
      "Remove user accounts while keeping their history."
    )
  })

  it("completes a partly selected group without touching other groups", async () => {
    const change = vi.fn()
    render(
      <PermissionSelector
        groups={groups}
        value={["reports.view", "accounts.view"]}
        onChange={change}
      />
    )
    const group = screen.getByRole("checkbox", {
      name: "Select all Accounts & Access permissions",
    })
    expect(group).toBePartiallyChecked()
    await userEvent.click(group)
    expect(change).toHaveBeenCalledWith([
      "reports.view",
      "accounts.view",
      "accounts.delete",
    ])
  })
})
