import { screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { describe, expect, it } from "vitest"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"

const origin = "https://api.vmis.test"
const identity = {
  id: "actor-1",
  email: "actor@example.test",
  username: "actor",
  status: "ACTIVE",
  permissions: ["users.read"],
}

describe("permission gate and current identity", () => {
  it("renders only after the authenticated identity grants access", async () => {
    setAccessToken("synthetic-access")
    let authorization: string | null = null
    server.use(
      http.get(`${origin}/api/v1/auth/me`, ({ request }) => {
        authorization = request.headers.get("authorization")
        return HttpResponse.json({ data: identity })
      })
    )
    renderWithProviders(
      <PermissionGate permissions="users.read">
        <p>Private user directory</p>
      </PermissionGate>
    )

    expect(screen.getByRole("status")).toHaveTextContent("Loading access")
    expect(await screen.findByText("Private user directory")).toBeVisible()
    expect(authorization).toBe("Bearer synthetic-access")
  })

  it("denies a user without the required permission", async () => {
    setAccessToken("synthetic-access")
    server.use(
      http.get(`${origin}/api/v1/auth/me`, () =>
        HttpResponse.json({ data: { ...identity, permissions: [] } })
      )
    )
    renderWithProviders(
      <PermissionGate permissions="users.read">
        <p>Private user directory</p>
      </PermissionGate>
    )

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "You don't have access"
    )
    expect(screen.queryByText("Private user directory")).not.toBeInTheDocument()
  })

  it("offers a retry after identity loading fails", async () => {
    setAccessToken("synthetic-access")
    let calls = 0
    server.use(
      http.get(`${origin}/api/v1/auth/me`, () => {
        calls += 1
        return calls === 1
          ? HttpResponse.json(
              { detail: "Service unavailable" },
              { status: 503 }
            )
          : HttpResponse.json({ data: identity })
      })
    )
    renderWithProviders(
      <PermissionGate permissions="users.read">
        <p>Private user directory</p>
      </PermissionGate>
    )

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Service unavailable"
    )
    await userEvent
      .setup()
      .click(screen.getByRole("button", { name: "Try again" }))
    expect(await screen.findByText("Private user directory")).toBeVisible()
    expect(calls).toBe(2)
  })
})
