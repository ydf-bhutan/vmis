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
      { code: "accounts.delete", label: "Delete user accounts" },
    ],
  },
]

describe("permission choices", () => {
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
    await userEvent.click(
      screen.getByRole("button", { name: "Clear displayed permissions" })
    )
    expect(change).toHaveBeenCalledWith(["accounts.view", "reports.view"])
  })
})
