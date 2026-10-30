import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"
import { PermissionSelector } from "./permission-selector"
import type { PermissionGroup } from "../data/permission-groups"

const groups: PermissionGroup[] = [
  {
    module: "skills",
    title: "Skills",
    category: "Categories & Frameworks",
    permissions: [
      { code: "skills.read", label: "View skills" },
      { code: "skills.create", label: "Create skills" },
      { code: "skills.delete", label: "Delete skills" },
    ],
    capabilities: [
      {
        id: "skills.manage",
        name: "Manage skills",
        description: "View and create skill choices.",
        codes: ["skills.read", "skills.create"],
        risk: "standard",
      },
      {
        id: "skills.delete",
        name: "Delete skills",
        description: "Permanently delete unused skills.",
        codes: ["skills.delete"],
        risk: "destructive",
      },
    ],
  },
]

describe("permission choices", () => {
  it("describes partial access without silently adding grants", async () => {
    const change = vi.fn()
    render(
      <PermissionSelector
        groups={groups}
        value={["skills.read"]}
        onChange={change}
      />
    )
    const manage = screen.getByRole("checkbox", { name: "Manage skills" })
    expect(manage).toHaveAttribute("aria-checked", "mixed")
    expect(screen.getByText("View and create skill choices.")).toBeVisible()
    expect(screen.getByText("Custom access")).toBeVisible()
    expect(change).not.toHaveBeenCalled()
    await userEvent.click(manage)
    expect(change).toHaveBeenCalledWith(["skills.read", "skills.create"])
  })

  it("only clears displayed search results and retains unrelated rights", async () => {
    const change = vi.fn()
    render(
      <PermissionSelector
        groups={groups}
        value={["skills.read", "skills.delete", "users.read"]}
        onChange={change}
      />
    )
    await userEvent.type(
      screen.getByRole("textbox", { name: "Search permissions" }),
      "permanently"
    )
    expect(
      screen.queryByRole("checkbox", { name: "Manage skills" })
    ).not.toBeInTheDocument()
    await userEvent.click(
      screen.getByRole("button", { name: "Clear displayed permissions" })
    )
    expect(change).toHaveBeenCalledWith(["skills.read", "users.read"])
  })

  it("can expose individual actions without changing a partial role", async () => {
    const change = vi.fn()
    render(
      <PermissionSelector
        groups={groups}
        value={["skills.read"]}
        onChange={change}
      />
    )
    await userEvent.click(
      screen.getByRole("button", { name: "Customize individual actions" })
    )
    expect(screen.getByRole("checkbox", { name: "View skills" })).toBeChecked()
    expect(
      screen.getByRole("checkbox", { name: "Create skills" })
    ).not.toBeChecked()
    expect(change).not.toHaveBeenCalled()
  })
})
