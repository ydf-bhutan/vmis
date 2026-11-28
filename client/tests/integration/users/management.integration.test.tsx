import { screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { UserDetailsPage } from "@/features/users/pages/user-details-page"
import { UsersPage } from "@/features/users/pages/users-page"
import type { ApiManagedUser } from "@/features/users/types/managed-user"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"

const origin = "https://api.vmis.test"
vi.mock("next/navigation", () => ({
  useParams: () => ({ userId: "user-1" }),
  useRouter: () => ({ refresh: vi.fn(), replace: vi.fn() }),
}))
beforeEach(() => {
  setAccessToken("synthetic-access")
  server.use(
    http.get(`${origin}/api/v1/auth/me`, () =>
      HttpResponse.json({
        data: { id: "administrator-1", permissions: ["users.read"] },
      })
    )
  )
})
const user: ApiManagedUser = {
  id: "user-1",
  email: "pema@example.test",
  status: "ACTIVE",
  full_name: "Pema Dorji",
  username: "pema",
  first_name: "Pema",
  middle_name: null,
  last_name: "Dorji",
  permissions: [],
  invitation_status: "ACCEPTED",
  roles: [{ id: "role-1", code: "ADMIN", name: "Administrator" }],
  email_verified_at: null,
  last_login_at: null,
  created_at: "2026-10-01T00:00:00Z",
  updated_at: "2026-10-01T00:00:00Z",
}

function page(rows: ApiManagedUser[], pageNumber: number, hasNext: boolean) {
  return HttpResponse.json({
    data: rows,
    meta: {
      page: pageNumber,
      page_size: 100,
      total: 2,
      has_next: hasNext,
    },
  })
}

describe("managed user list and status updates", () => {
  it("collects server pages and filters the displayed users", async () => {
    setAccessToken("synthetic-access")
    const fetchedPages: string[] = []
    server.use(
      http.get(`${origin}/api/v1/users`, ({ request }) => {
        const number = new URL(request.url).searchParams.get("page") ?? ""
        fetchedPages.push(number)
        return number === "1"
          ? page([user], 1, true)
          : page(
              [
                {
                  ...user,
                  id: "user-2",
                  full_name: "Sonam Wangmo",
                  email: "sonam@example.test",
                },
              ],
              2,
              false
            )
      })
    )
    renderWithProviders(<UsersPage />)

    expect(await screen.findByText("Pema Dorji")).toBeVisible()
    expect(await screen.findByText("Sonam Wangmo")).toBeVisible()
    expect(fetchedPages).toEqual(["1", "2"])

    await userEvent
      .setup()
      .type(screen.getByRole("textbox", { name: "Search users" }), "Sonam")
    expect(screen.getByText("Sonam Wangmo")).toBeVisible()
    expect(screen.queryByText("Pema Dorji")).not.toBeInTheDocument()
  })

  it("updates status through the API and refreshes the displayed state", async () => {
    setAccessToken("synthetic-access")
    let status: ApiManagedUser["status"] = "ACTIVE"
    const actions: string[] = []
    server.use(
      http.get(`${origin}/api/v1/auth/me`, () =>
        HttpResponse.json({
          data: {
            id: "administrator-1",
            permissions: ["users.read", "users.deactivate", "users.activate"],
          },
        })
      ),
      http.get(`${origin}/api/v1/users`, () =>
        page([{ ...user, status }], 1, false)
      ),
      http.post(`${origin}/api/v1/users/user-1/:action`, ({ params }) => {
        actions.push(String(params.action))
        status = params.action === "activate" ? "ACTIVE" : "DEACTIVATED"
        return HttpResponse.json({ data: { ...user, status } })
      })
    )
    renderWithProviders(<UsersPage />)
    await userEvent.click(
      await screen.findByRole("switch", { name: "Deactivate Pema Dorji" })
    )
    await waitFor(() => expect(actions).toEqual(["deactivate"]))
    expect(
      await screen.findByRole("switch", { name: "Activate Pema Dorji" })
    ).not.toBeChecked()
  })

  it("offers a retry when the user list fails", async () => {
    setAccessToken("synthetic-access")
    let calls = 0
    server.use(
      http.get(`${origin}/api/v1/users`, () => {
        calls += 1
        return calls === 1
          ? HttpResponse.json({ detail: "Unavailable" }, { status: 403 })
          : page([user], 1, false)
      })
    )
    renderWithProviders(<UsersPage />)

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Could not load users"
    )
    await userEvent.setup().click(screen.getByRole("button", { name: "Retry" }))
    expect(await screen.findByText("Pema Dorji")).toBeVisible()
    expect(calls).toBe(2)
  })
})

describe("read-only account management", () => {
  it("saves edits from the profile layout and keeps the current roles", async () => {
    let saved: Record<string, unknown> | undefined
    server.use(
      http.get(`${origin}/api/v1/auth/me`, () =>
        HttpResponse.json({
          data: {
            id: "administrator-1",
            permissions: ["users.read", "users.update", "roles.assign"],
          },
        })
      ),
      http.get(`${origin}/api/v1/users/user-1`, () =>
        HttpResponse.json({ data: user })
      ),
      http.get(`${origin}/api/v1/lookups/roles`, () =>
        HttpResponse.json({ data: [] })
      ),
      http.put(`${origin}/api/v1/users/user-1`, async ({ request }) => {
        saved = (await request.json()) as Record<string, unknown>
        return HttpResponse.json({ data: user })
      })
    )
    renderWithProviders(<UserDetailsPage />)
    const actor = userEvent.setup()
    expect(await screen.findByRole("button", { name: "Edit" })).toBeVisible()
    expect(
      screen.queryByRole("button", { name: "Save Changes" })
    ).not.toBeInTheDocument()
    await actor.click(screen.getByRole("button", { name: "Edit" }))
    let firstName = await screen.findByRole("textbox", { name: /First name/ })
    await actor.clear(firstName)
    await actor.type(firstName, "Sonam")
    await actor.click(screen.getByRole("button", { name: "Cancel" }))
    expect(
      screen.queryByRole("textbox", { name: /First name/ })
    ).not.toBeInTheDocument()
    await actor.click(screen.getByRole("button", { name: "Edit" }))
    firstName = await screen.findByRole("textbox", { name: /First name/ })
    expect(firstName).toHaveValue("Pema")
    await actor.clear(firstName)
    await actor.type(firstName, "Sonam")
    await actor.click(screen.getByRole("button", { name: "Save Changes" }))
    await waitFor(() => expect(saved?.first_name).toBe("Sonam"))
    expect(saved).not.toHaveProperty("role_id")
    expect(await screen.findByRole("button", { name: "Edit" })).toBeVisible()
    expect(
      screen.queryByRole("button", { name: "Save Changes" })
    ).not.toBeInTheDocument()
  })

  it("renders account details without mounting the editor or unauthorized lookups", async () => {
    server.use(
      http.get(`${origin}/api/v1/users/user-1`, () =>
        HttpResponse.json({ data: user })
      )
    )
    renderWithProviders(<UserDetailsPage />)
    expect(
      await screen.findByRole("heading", { name: "Pema Dorji" })
    ).toBeVisible()
    expect(
      screen.queryByRole("button", { name: "Save Changes" })
    ).not.toBeInTheDocument()
    expect(screen.queryByRole("switch")).not.toBeInTheDocument()
    expect(
      screen.queryByRole("button", { name: "Send recovery link" })
    ).not.toBeInTheDocument()
    expect(screen.queryByRole("textbox")).not.toBeInTheDocument()
  })

  it("only offers reactivation to a role granted reactivation", async () => {
    server.use(
      http.get(`${origin}/api/v1/auth/me`, () =>
        HttpResponse.json({
          data: {
            id: "administrator-1",
            permissions: ["users.read", "users.activate"],
          },
        })
      ),
      http.get(`${origin}/api/v1/users`, () =>
        page(
          [
            user,
            {
              ...user,
              id: "user-2",
              status: "DEACTIVATED",
              full_name: "Sonam Wangmo",
            },
          ],
          1,
          false
        )
      )
    )
    renderWithProviders(<UsersPage />)
    expect(await screen.findByText("Pema Dorji")).toBeVisible()
    expect(
      screen.queryByRole("switch", { name: "Deactivate Pema Dorji" })
    ).not.toBeInTheDocument()
    expect(
      await screen.findByRole("switch", { name: "Activate Sonam Wangmo" })
    ).toBeVisible()
  })
})
