import { screen } from "@testing-library/react"
import { http, HttpResponse } from "msw/http"
import { expect, it } from "vitest"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { RolesPermissionsPage } from "@/features/permissions/pages/roles-permissions-page"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"

it("lets read-only role readers see roles without requesting the permission administration API", async () => {
  setAccessToken("synthetic-access")
  const origin = "https://api.vmis.test"
  server.use(
    http.get(`${origin}/api/v1/auth/me`, () =>
      HttpResponse.json({ data: { id: "reader", permissions: ["roles.read"] } })
    ),
    http.get(`${origin}/api/v1/roles`, () =>
      HttpResponse.json({
        data: [
          {
            id: "role-1",
            code: "REVIEWER",
            name: "Regional reviewer",
            description: "Review assigned records.",
            is_active: true,
            is_system_role: false,
            assigned_user_count: 2,
            permissions: ["volunteers.read_scoped"],
          },
        ],
        meta: { page: 1, page_size: 100, has_next: false, total: 1 },
      })
    )
  )
  // Unhandled requests fail the test: no catalog endpoint is registered.
  renderWithProviders(<RolesPermissionsPage />)
  expect(await screen.findByText("Regional reviewer")).toBeVisible()
  expect(screen.queryByRole("switch")).not.toBeInTheDocument()
  expect(
    screen.queryByRole("button", { name: "Edit Regional reviewer" })
  ).not.toBeInTheDocument()
  expect(
    screen.queryByRole("link", { name: "New Role" })
  ).not.toBeInTheDocument()
  expect(
    screen.queryByRole("status", { name: "Loading roles" })
  ).not.toBeInTheDocument()
})
