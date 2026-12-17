import { screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { beforeEach, expect, it, vi } from "vitest"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { UserCreatePage } from "@/features/users/pages/user-create-page"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"

const origin = "https://api.vmis.test"
const push = vi.hoisted(() => vi.fn())
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }))

beforeEach(() => {
  push.mockClear()
  setAccessToken("synthetic-access")
  server.use(
    http.get(`${origin}/api/v1/auth/me`, () =>
      HttpResponse.json({
        data: {
          id: "administrator-1",
          permissions: ["users.create", "roles.assign"],
        },
      })
    ),
    http.get(`${origin}/api/v1/lookups/roles`, () =>
      HttpResponse.json({
        data: [{ id: "role-1", name: "User", is_active: true }],
      })
    )
  )
})

async function fill(user: ReturnType<typeof userEvent.setup>) {
  await user.type(await screen.findByLabelText(/First name/), " Pema ")
  await user.type(screen.getByLabelText(/Email address/), "pema@example.test")
  const role = screen.getByRole("combobox", { name: /Role/ })
  await waitFor(() => expect(role).toBeEnabled())
  await user.click(role)
  await user.click(await screen.findByRole("option", { name: "User" }))
}

it("invites a user without asking for a username", async () => {
  const bodies: unknown[] = []
  server.use(
    http.post(`${origin}/api/v1/users`, async ({ request }) => {
      bodies.push(await request.json())
      return HttpResponse.json(
        {
          data: {
            id: "user-1",
            email: "pema@example.test",
            username: "pema.1",
            status: "PENDING",
            full_name: "Pema",
            first_name: "Pema",
            last_name: null,
            roles: [],
            permissions: [],
            invitation_status: "PENDING",
            email_verified_at: null,
            last_login_at: null,
            created_at: "2026-10-01T00:00:00Z",
            updated_at: "2026-10-01T00:00:00Z",
          },
        },
        { status: 201 }
      )
    })
  )
  const user = userEvent.setup()
  renderWithProviders(<UserCreatePage />)
  await fill(user)
  expect(screen.queryByLabelText(/Username/)).not.toBeInTheDocument()
  await user.click(screen.getByRole("button", { name: "Send invitation" }))
  await waitFor(() => expect(push).toHaveBeenCalledWith("/dashboard/users"))
  expect(bodies).toEqual([
    {
      first_name: "Pema",
      last_name: null,
      email: "pema@example.test",
      role_id: "role-1",
    },
  ])
})

it("marks missing fields and an email that is already registered", async () => {
  server.use(
    http.post(`${origin}/api/v1/users`, () =>
      HttpResponse.json(
        { detail: "Email or username already registered" },
        { status: 409 }
      )
    )
  )
  const user = userEvent.setup()
  renderWithProviders(<UserCreatePage />)
  const send = await screen.findByRole("button", { name: "Send invitation" })
  await waitFor(() => expect(send).toBeEnabled())
  await user.click(send)
  expect(await screen.findByText("Enter a first name.")).toBeVisible()
  expect(screen.getByText("Enter a valid email address.")).toBeVisible()
  expect(screen.getByText("Select a role.")).toBeVisible()
  await fill(user)
  await user.click(send)
  expect(
    await screen.findByText(
      "An account with this email address already exists."
    )
  ).toBeVisible()
  expect(push).not.toHaveBeenCalled()
})
