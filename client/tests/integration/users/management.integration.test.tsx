import { screen, waitFor, within } from "@testing-library/react"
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

  it("counts every account by status and filters the list by a card", async () => {
    const people = (
      ["PENDING", "ACTIVE", "SUSPENDED", "DEACTIVATED"] as const
    ).map((status) => ({
      ...user,
      id: status,
      email: `${status.toLowerCase()}@example.test`,
      full_name: `Person ${status.toLowerCase()}`,
      status,
    }))
    server.use(http.get(`${origin}/api/v1/users`, () => page(people, 1, false)))
    renderWithProviders(<UsersPage />)
    await screen.findByText("Person active")
    const cards = within(
      screen.getByRole("group", { name: "User accounts by status" })
    ).getAllByRole("button")
    expect(cards.map((card) => card.textContent)).toEqual([
      "Pending1",
      "Active1",
      "Inactive2",
    ])

    // Suspended and deactivated accounts are both inactive on this page.
    const actor = userEvent.setup()
    await actor.click(cards[2])
    expect(cards[2]).toHaveAttribute("aria-pressed", "true")
    expect(screen.getByText("Person suspended")).toBeVisible()
    expect(screen.getByText("Person deactivated")).toBeVisible()
    expect(screen.queryByText("Person active")).not.toBeInTheDocument()

    // A search narrows the list, not the numbers.
    await actor.type(
      screen.getByRole("textbox", { name: "Search users" }),
      "deactivated"
    )
    expect(screen.queryByText("Person suspended")).not.toBeInTheDocument()
    expect(cards[2]).toHaveTextContent("Inactive2")
    await actor.clear(screen.getByRole("textbox", { name: "Search users" }))
    await actor.click(cards[2])
    expect(cards[2]).toHaveAttribute("aria-pressed", "false")
    expect(screen.getByText("Person active")).toBeVisible()
  })

  it("shows no numbers when the accounts cannot be loaded", async () => {
    server.use(
      http.get(`${origin}/api/v1/users`, () =>
        HttpResponse.json({ detail: "No" }, { status: 400 })
      )
    )
    renderWithProviders(<UsersPage />)
    const group = await screen.findByRole("group", {
      name: "User accounts by status",
    })
    await waitFor(() => expect(within(group).getAllByText("—")).toHaveLength(3))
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
    await actor.click(screen.getByRole("button", { name: "Close" }))
    await actor.click(
      await screen.findByRole("button", { name: "Leave without saving" })
    )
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

describe("roles and linked profiles", () => {
  it("filters accounts by any assigned role and clears the filter", async () => {
    server.use(
      http.get(`${origin}/api/v1/users`, () =>
        page(
          [
            user,
            {
              ...user,
              id: "user-2",
              full_name: "Sonam Wangmo",
              roles: [
                { id: "role-2", code: "VOLUNTEER", name: "Volunteer" },
                {
                  id: "role-3",
                  code: "CLUSTER_COORDINATOR",
                  name: "Cluster Coordinator",
                },
              ],
            },
            { ...user, id: "user-3", full_name: "Karma Lhamo", roles: [] },
          ],
          1,
          false
        )
      )
    )
    renderWithProviders(<UsersPage />)
    const actor = userEvent.setup()
    await screen.findByText("Pema Dorji")
    async function choose(role: string) {
      await actor.click(screen.getByRole("button", { name: /^Role/ }))
      await actor.click(
        await screen.findByRole("menuitemradio", { name: role })
      )
    }
    await choose("Cluster Coordinator")
    expect(screen.getByText("Sonam Wangmo")).toBeVisible()
    expect(screen.queryByText("Pema Dorji")).not.toBeInTheDocument()
    await choose("Unassigned")
    expect(screen.getByText("Karma Lhamo")).toBeVisible()
    expect(screen.queryByText("Sonam Wangmo")).not.toBeInTheDocument()
    expect(
      screen.getByRole("button", { name: "Role: Unassigned" })
    ).toBeVisible()
    await choose("All roles")
    expect(screen.getByText("Pema Dorji")).toBeVisible()
  })

  it("links only to the profiles the API says the viewer can open", async () => {
    server.use(
      http.get(`${origin}/api/v1/users/user-1`, () =>
        HttpResponse.json({
          data: {
            ...user,
            can_view_volunteer_profile: true,
            can_view_coordinator_profile: false,
          },
        })
      )
    )
    renderWithProviders(<UserDetailsPage />)
    expect(
      await screen.findByRole("link", { name: "View volunteer profile" })
    ).toHaveAttribute("href", "/dashboard/volunteers/user-1")
    expect(
      screen.queryByRole("link", { name: "View coordinator profile" })
    ).not.toBeInTheDocument()
  })
})

describe("account row menu", () => {
  it("offers only the actions the viewer can take", async () => {
    server.use(
      http.get(`${origin}/api/v1/auth/me`, () =>
        HttpResponse.json({
          data: {
            id: "administrator-1",
            permissions: [
              "users.read",
              "users.update",
              "roles.assign",
              "users.delete",
              "users.send_recovery_link",
            ],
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
              full_name: "Sonam Wangmo",
              roles: [{ id: "role-2", code: "USER", name: "User" }],
            },
          ],
          1,
          false
        )
      )
    )
    renderWithProviders(<UsersPage />)
    const actor = userEvent.setup()
    const labels = async (name: string) => {
      await actor.click(
        await screen.findByRole("button", { name: `Actions for ${name}` })
      )
      return (await screen.findAllByRole("menuitem")).map((item) =>
        item.textContent?.trim()
      )
    }
    // Administrator accounts are protected from deletion.
    expect(await labels("Pema Dorji")).toEqual([
      "View details",
      "Edit details",
      "Send recovery link",
    ])
    await actor.keyboard("{Escape}")
    await waitFor(() =>
      expect(screen.queryByRole("menuitem")).not.toBeInTheDocument()
    )
    expect(await labels("Sonam Wangmo")).toEqual([
      "View details",
      "Edit details",
      "Send recovery link",
      "Delete account",
    ])
    expect(
      screen.getByRole("menuitem", { name: "Edit details" })
    ).toHaveAttribute("href", "/dashboard/users/user-2?edit=true")
    await actor.click(screen.getByRole("menuitem", { name: "Delete account" }))
    expect(
      await screen.findByRole("heading", { name: "Delete user account?" })
    ).toBeVisible()
  })
})

describe("administrator profile details", () => {
  const bhutan = {
    id: "country-bt",
    name: "Bhutan",
    code: "BT",
    is_bhutan: true,
    is_active: true,
  }
  const portfolio = {
    account: { id: "user-1", email: user.email, permissions: [] },
    roles: [],
    approved_records: [],
    profile_records: [],
    profile: {
      first_name: "Pema",
      last_name: "Dorji",
      cid: "11223344556",
      cid_status: "HAS_CID",
      nationality_country_id: "country-bt",
      date_of_birth: "2000-01-31",
      gender: "FEMALE",
      phone: "+97517234567",
      marital_status: "Single",
      country_id: null,
      location_id: null,
      address_text: null,
      bio: "Enjoys mentoring",
    },
    participation: {
      qualification_id: null,
      qualification: "Bachelor's degree",
      skills: [],
      education_details: "Sherubtse College",
      motivation: null,
    },
    country: null,
    location_path: [],
    membership: {
      organization_id: "org-1",
      organization_name: "Yangchenphug HSS",
      status: "ACTIVE",
    },
    eligibility: {},
    organization_assignments: [],
    administrative_area_assignments: [],
  }
  function setup(permissions: string[], patchStatus = 200) {
    const calls: string[] = []
    const patches: unknown[] = []
    server.use(
      http.get(`${origin}/api/v1/auth/me`, () =>
        HttpResponse.json({ data: { id: "administrator-1", permissions } })
      ),
      http.get(`${origin}/api/v1/users/user-1`, () =>
        HttpResponse.json({
          data: {
            ...user,
            roles: [{ id: "role-2", code: "USER", name: "User" }],
            can_manage_profile: true,
            can_view_volunteer_profile: true,
          },
        })
      ),
      http.get(`${origin}/api/v1/admin/users/user-1/portfolio`, () =>
        HttpResponse.json({ data: portfolio })
      ),
      http.get(`${origin}/api/v1/lookups/roles`, () =>
        HttpResponse.json({ data: [] })
      ),
      http.get(`${origin}/api/v1/public/qualifications`, () =>
        HttpResponse.json({
          data: [],
          meta: { page: 1, page_size: 100, total: 0, has_next: false },
        })
      ),
      http.get(`${origin}/api/v1/locations/countries`, () =>
        HttpResponse.json({
          data: [bhutan],
          meta: { page: 1, page_size: 100, total: 1, has_next: false },
        })
      ),
      http.put(`${origin}/api/v1/users/user-1`, () => {
        calls.push("account")
        return HttpResponse.json({ data: user })
      }),
      http.patch(
        `${origin}/api/v1/admin/users/user-1/portfolio`,
        async ({ request }) => {
          calls.push("profile")
          patches.push(await request.json())
          return patchStatus === 200
            ? HttpResponse.json({ data: portfolio })
            : HttpResponse.json(
                { detail: "This CID is already in use." },
                { status: patchStatus }
              )
        }
      )
    )
    return { calls, patches }
  }

  it("shows every detail and groups the account actions", async () => {
    setup(["users.read", "users.delete", "users.send_recovery_link"])
    renderWithProviders(<UserDetailsPage />)
    for (const text of [
      "+97517234567",
      "31 Jan 2000",
      "11223344556",
      "Bachelor's degree",
      "Sherubtse College",
      "Enjoys mentoring",
      "Yangchenphug HSS",
      "Bhutan",
    ])
      expect(await screen.findByText(text)).toBeVisible()
    const actor = userEvent.setup()
    await actor.click(screen.getByRole("button", { name: "Other actions" }))
    expect(
      await screen.findByRole("menuitem", { name: "View volunteer profile" })
    ).toHaveAttribute("href", "/dashboard/volunteers/user-1")
    expect(
      screen.getByRole("menuitem", { name: "Send recovery link" })
    ).toBeVisible()
    await actor.click(screen.getByRole("menuitem", { name: "Delete account" }))
    expect(
      await screen.findByRole("heading", { name: "Delete user account?" })
    ).toBeVisible()
  })

  it("opens ready to edit from the list and waits for the profile", async () => {
    setup(["users.read", "users.update", "roles.assign"])
    renderWithProviders(<UserDetailsPage startEditing />)
    expect(
      await screen.findByRole("textbox", { name: "Short introduction" })
    ).toHaveValue("Enjoys mentoring")
    await userEvent.click(screen.getByRole("button", { name: "Close" }))
    expect(await screen.findByRole("button", { name: "Edit" })).toBeVisible()
  })

  it("saves only the changed profile details after the account", async () => {
    const { calls, patches } = setup([
      "users.read",
      "users.update",
      "roles.assign",
    ])
    renderWithProviders(<UserDetailsPage />)
    const actor = userEvent.setup()
    await screen.findByText("+97517234567")
    await actor.click(screen.getByRole("button", { name: "Edit" }))
    const cid = await screen.findByRole("textbox", { name: /CID number/ })
    await actor.clear(cid)
    await actor.type(cid, "123")
    await actor.click(screen.getByRole("button", { name: "Save Changes" }))
    expect(
      await screen.findByText("Enter an 11-digit CID number.")
    ).toBeVisible()
    expect(calls).toEqual([])
    await actor.clear(cid)
    await actor.type(cid, "99887766554")
    const bio = screen.getByRole("textbox", { name: "Short introduction" })
    await actor.clear(bio)
    await actor.click(screen.getByRole("button", { name: "Save Changes" }))
    await waitFor(() => expect(calls).toEqual(["account", "profile"]))
    expect(patches).toEqual([{ personal: { cid: "99887766554", bio: null } }])
    expect(await screen.findByRole("button", { name: "Edit" })).toBeVisible()
  })

  it("keeps the form open and explains a partly saved change", async () => {
    setup(["users.read", "users.update", "roles.assign"], 409)
    renderWithProviders(<UserDetailsPage />)
    const actor = userEvent.setup()
    await screen.findByText("+97517234567")
    await actor.click(screen.getByRole("button", { name: "Edit" }))
    const cid = await screen.findByRole("textbox", { name: /CID number/ })
    await actor.clear(cid)
    await actor.type(cid, "99887766554")
    await actor.click(screen.getByRole("button", { name: "Save Changes" }))
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "The account details were saved, but the profile details were not. This CID is already in use."
    )
    expect(screen.getByRole("textbox", { name: /CID number/ })).toHaveValue(
      "99887766554"
    )
  })
})
