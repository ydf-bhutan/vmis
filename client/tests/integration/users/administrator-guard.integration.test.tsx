import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { SecurityPanel } from "@/features/account/components/security-panel"
import type { AccountSettings } from "@/features/account/types/account"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { PermissionSelector } from "@/features/permissions/components/permission-selector"
import { UserDetailsPage } from "@/features/users/pages/user-details-page"
import { UsersPage } from "@/features/users/pages/users-page"
import type { ApiManagedUser } from "@/features/users/types/managed-user"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"

const origin = "https://api.vmis.test"
vi.mock("next/navigation", () => ({
  useParams: () => ({ userId: "admin-1" }),
  useRouter: () => ({ refresh: vi.fn(), replace: vi.fn() }),
}))

const administrator: ApiManagedUser = {
  id: "admin-1",
  email: "pema@example.test",
  status: "ACTIVE",
  full_name: "Pema Dorji",
  username: "pema",
  first_name: "Pema",
  last_name: "Dorji",
  permissions: [],
  invitation_status: "ACCEPTED",
  roles: [{ id: "role-1", code: "ADMIN", name: "Administrator" }],
  email_verified_at: "2026-10-01T00:00:00Z",
  last_login_at: null,
  created_at: "2026-10-01T00:00:00Z",
  updated_at: "2026-10-01T00:00:00Z",
}

const settings: AccountSettings = {
  account: {
    id: "admin-1",
    email: "pema@example.test",
    username: "pema",
    status: "ACTIVE",
    permissions: [],
  },
  roles: [],
  email_verified_at: null,
  last_login_at: null,
  password_changed_at: null,
  created_at: "2026-10-01T00:00:00Z",
}

beforeEach(() => {
  setAccessToken("synthetic-access")
  server.use(
    http.get(`${origin}/api/v1/auth/me`, () =>
      HttpResponse.json({
        data: {
          id: "admin-1",
          permissions: [
            "users.read",
            "users.update",
            "roles.assign",
            "users.activate",
            "users.deactivate",
          ],
          role_codes: ["ADMIN"],
        },
      })
    ),
    http.get(`${origin}/api/v1/users/admin-1`, () =>
      HttpResponse.json({ data: administrator })
    )
  )
})

describe("the only administrator's own account", () => {
  it("explains why it cannot be deleted and how to continue", () => {
    renderWithProviders(
      <SecurityPanel data={{ ...settings, is_only_administrator: true }} />
    )
    const button = screen.getByRole("button", { name: "Delete account" })
    expect(button).toBeDisabled()
    expect(button).toHaveAccessibleDescription(/only active administrator/)
    expect(
      screen.getByRole("link", { name: "Invite another administrator" })
    ).toHaveAttribute("href", "/dashboard/users/new")
  })

  it("can be deleted when another administrator exists", () => {
    renderWithProviders(
      <SecurityPanel data={{ ...settings, is_only_administrator: false }} />
    )
    expect(screen.getByRole("button", { name: "Delete account" })).toBeEnabled()
    expect(screen.queryByText(/only active administrator/)).toBeNull()
  })
})

describe("an administrator's own user record", () => {
  it("offers no way to deactivate it or change its role", async () => {
    renderWithProviders(<UserDetailsPage startEditing />)
    expect(
      await screen.findByText(/cannot remove your own administrator role/)
    ).toBeVisible()
    expect(screen.getByText(/cannot deactivate your own account/)).toBeVisible()
    expect(screen.queryByRole("switch")).not.toBeInTheDocument()
    // Requesting the role choices would fail this test as unhandled.
    expect(screen.queryByRole("combobox")).not.toBeInTheDocument()
  })

  it("has no status switch in the list, while other accounts keep theirs", async () => {
    server.use(
      http.get(`${origin}/api/v1/users`, () =>
        HttpResponse.json({
          data: [
            administrator,
            { ...administrator, id: "admin-2", full_name: "Sonam Wangmo" },
          ],
          meta: { page: 1, page_size: 100, total: 2, has_next: false },
        })
      )
    )
    renderWithProviders(<UsersPage />)
    expect(
      await screen.findByRole("switch", { name: "Deactivate Sonam Wangmo" })
    ).toBeEnabled()
    await waitFor(() =>
      expect(
        screen.queryByRole("switch", { name: "Deactivate Pema Dorji" })
      ).not.toBeInTheDocument()
    )
  })
})

describe("critical administrator permissions", () => {
  const groups = [
    {
      module: "Users",
      title: "Users",
      permissions: [
        { code: "access.administer", label: "Manage roles" },
        { code: "accounts.remove", label: "Delete accounts" },
      ],
    },
    {
      module: "System",
      title: "System",
      permissions: [{ code: "audit.review", label: "View audit logs" }],
    },
  ] as const

  it("stay on when a group or search result is cleared", async () => {
    const change = vi.fn()
    const actor = userEvent.setup()
    renderWithProviders(
      <PermissionSelector
        groups={groups.map((group) => ({
          ...group,
          permissions: [...group.permissions],
        }))}
        value={["access.administer", "accounts.remove", "audit.review"]}
        required={["access.administer", "audit.review"]}
        onChange={change}
      />
    )
    expect(
      within(screen.getByRole("note")).getByText(/always on/)
    ).toBeVisible()
    const locked = screen.getByRole("checkbox", { name: "Manage roles" })
    expect(locked).toHaveAttribute("aria-disabled", "true")
    expect(locked).toHaveAccessibleDescription(/Always on/)
    await actor.click(locked)
    expect(change).not.toHaveBeenCalled()
    expect(
      screen.getByRole("checkbox", { name: "Select all System permissions" })
    ).toHaveAttribute("aria-disabled", "true")

    await actor.click(
      screen.getByRole("checkbox", { name: "Select all Users permissions" })
    )
    expect(change).toHaveBeenLastCalledWith([
      "access.administer",
      "audit.review",
    ])
    await actor.type(
      screen.getByRole("textbox", { name: "Search permissions" }),
      "manage"
    )
    await actor.click(screen.getByRole("button", { name: "Clear results" }))
    expect(change).toHaveBeenLastCalledWith([
      "access.administer",
      "accounts.remove",
      "audit.review",
    ])
  })
})
