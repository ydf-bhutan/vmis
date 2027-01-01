import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { expect, it, vi } from "vitest"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { CoordinatorsPage } from "@/features/coordinators/pages/coordinators-page"
import { PublicProfileEditorPage } from "@/features/public-coordinators/pages/profile-editor-page"
import { server } from "@/tests/mocks/server"
import { renderWithProviders } from "@/tests/render"

const { push } = vi.hoisted(() => ({ push: vi.fn() }))

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push }),
  usePathname: () => "/dashboard/coordinators",
  useParams: () => ({}),
}))

it("uses the read-only directory for the scoped grant", async () => {
  const origin = "https://api.vmis.test/api/v1"
  const scoped = vi.fn(({ request }: { request: Request }) => {
    const search = new URL(request.url).searchParams.get("search")
    return HttpResponse.json({
      data: search
        ? []
        : [
            {
              id: "appointment",
              full_name: "Pema Dorji",
              organization_name: "Community School",
              started_at: "2026-01-01T00:00:00Z",
            },
          ],
      meta: { total_items: search ? 0 : 1 },
    })
  })
  const global = vi.fn(() => HttpResponse.json({}, { status: 403 }))
  setAccessToken("synthetic-scoped-access")
  server.use(
    http.get(`${origin}/auth/me`, () =>
      HttpResponse.json({
        data: {
          id: "area-coordinator",
          permissions: ["coordinators.assignments.read_scoped"],
        },
      })
    ),
    http.get(`${origin}/admin/coordinators/scoped`, scoped),
    http.get(`${origin}/admin/coordinators`, global)
  )
  const user = userEvent.setup()
  renderWithProviders(<CoordinatorsPage />)
  const table = await screen.findByRole("table")
  expect(within(table).getByText("Pema Dorji")).toBeVisible()
  expect(within(table).getByText("Community School")).toBeVisible()
  expect(screen.queryByRole("tab")).not.toBeInTheDocument()
  expect(screen.queryByRole("button", { name: "Add Coordinator" })).toBeNull()
  await user.type(screen.getByPlaceholderText(/Search by coordinator/), "Paro")
  expect(await screen.findByText("No matching coordinators")).toBeVisible()
  expect(global).not.toHaveBeenCalled()
})

it("opens the public directory inside Coordinators and links to profile preview", async () => {
  const user = userEvent.setup()
  const origin = "https://api.vmis.test/api/v1"
  const profileRequest = vi.fn(() =>
    HttpResponse.json({
      data: [
        {
          id: "person",
          name: "Pema Dorji",
          avatar_file_id: "account-avatar",
          assignments: [],
          visibility: "PUBLISHED",
          review_status: "APPROVED",
        },
      ],
      meta: { total_items: 1 },
    })
  )
  setAccessToken("synthetic-staff-access")
  const avatarRequest = vi.fn(() =>
    HttpResponse.json({
      data: {
        file_id: "account-avatar",
        download_url: "https://storage.example.test/account-avatar.png",
        expires_at: new Date(Date.now() + 120_000).toISOString(),
      },
    })
  )
  server.use(
    http.get(`${origin}/auth/me`, () =>
      HttpResponse.json({
        data: {
          id: "reviewer",
          permissions: ["coordinators.assignments.read"],
        },
      })
    ),
    http.get(`${origin}/admin/coordinators`, () =>
      HttpResponse.json({ data: [], meta: { total_items: 0 } })
    ),
    http.get(`${origin}/admin/public-coordinators`, profileRequest),
    http.get(`${origin}/admin/coordinators/person/avatar-url`, avatarRequest)
  )
  const { rerender } = renderWithProviders(<CoordinatorsPage />)
  const directoryTab = await screen.findByRole("tab", {
    name: "Public directory",
  })
  expect(screen.getByRole("tab", { name: "Assignments" })).toHaveAttribute(
    "aria-selected",
    "true"
  )
  expect(profileRequest).not.toHaveBeenCalled()
  await user.click(directoryTab)
  expect(push).toHaveBeenCalledWith("/dashboard/coordinators/public-profiles", {
    scroll: false,
  })

  rerender(<CoordinatorsPage showPublicDirectory />)
  expect(screen.getByRole("tab", { name: "Public directory" })).toHaveAttribute(
    "aria-selected",
    "true"
  )
  const table = await screen.findByRole("table")
  await waitFor(() => expect(avatarRequest).toHaveBeenCalledTimes(1))
  await user.click(
    within(table).getByRole("button", { name: "Preview Pema Dorji" })
  )
  expect(push).toHaveBeenLastCalledWith(
    "/dashboard/coordinators/public-profiles/person?preview=1"
  )
})

it("previews read-only, then publishes a card directly without a submission", async () => {
  const user = userEvent.setup()
  const origin = "https://api.vmis.test/api/v1"
  const draft = {
    id: "revision",
    number: 1,
    portrait_file_id: "portrait",
    introduction: "I lead school clubs.",
    quote: null,
    status: "DRAFT",
    feedback: null,
    created_at: "2026-12-01T00:00:00Z",
  }
  const profile = {
    id: "person",
    name: "Pema Dorji",
    avatar_file_id: null,
    assignments: [],
    version: 1,
    visibility: "NOT_PUBLISHED",
    review_status: "DRAFT",
    draft,
    published: null,
    history: [
      {
        id: "h1",
        action: "SAVED",
        feedback: null,
        created_at: draft.created_at,
        revision_id: "revision",
      },
    ],
  }
  const publish = vi.fn(async ({ request }: { request: Request }) => {
    expect(await request.json()).toEqual({ version: 1 })
    return HttpResponse.json({
      data: {
        ...profile,
        version: 2,
        visibility: "PUBLISHED",
        review_status: "APPROVED",
        draft: { ...draft, status: "APPROVED" },
        published: { ...draft, status: "APPROVED" },
      },
    })
  })
  setAccessToken("synthetic-reviewer-access")
  server.use(
    http.get(`${origin}/auth/me`, () =>
      HttpResponse.json({
        data: {
          id: "reviewer",
          permissions: [
            "coordinators.assignments.read",
            "coordinators.assignments.manage",
          ],
        },
      })
    ),
    http.get(`${origin}/admin/public-coordinators/person`, () =>
      HttpResponse.json({ data: profile })
    ),
    http.get(
      `${origin}/admin/public-coordinators/person/portraits/revision`,
      () =>
        HttpResponse.json({
          data: {
            download_url: "https://storage.example.test/portrait.png",
            expires_at: new Date(Date.now() + 120_000).toISOString(),
          },
        })
    ),
    http.post(`${origin}/admin/public-coordinators/person/publish`, publish)
  )
  renderWithProviders(<PublicProfileEditorPage id="person" preview />)

  expect(await screen.findByLabelText("Short introduction")).toBeDisabled()
  await user.click(screen.getByRole("button", { name: "Publication history" }))
  expect(await screen.findByText(/^Saved ·/)).toBeVisible()
  expect(screen.queryByRole("button", { name: "Publish now" })).toBeNull()
  await user.click(screen.getByRole("button", { name: "Edit profile" }))
  expect(screen.getByLabelText("Short introduction")).toBeEnabled()

  await user.click(screen.getByRole("button", { name: "Publish now" }))
  const dialog = await screen.findByRole("alertdialog")
  expect(
    within(dialog).getByText(/without waiting for the coordinator/)
  ).toBeVisible()
  await user.click(within(dialog).getByRole("button", { name: "Publish" }))
  await waitFor(() => expect(publish).toHaveBeenCalledTimes(1))
})

it("ends only the selected active assignment from the coordinators list", async () => {
  const user = userEvent.setup()
  const origin = "https://api.vmis.test/api/v1"
  const coordinator = {
    id: "person",
    full_name: "Pema Dorji",
    username: "pema",
    account_status: "ACTIVE",
  }
  const started_at = "2026-01-01T00:00:00Z"
  const current = {
    id: "current",
    organization_id: "school",
    administrative_area_id: null,
    started_at,
    is_active: true,
  }
  const other = {
    ...current,
    id: "other",
    organization_id: "centre",
  }
  const deactivate = vi.fn(() => {
    current.is_active = false
    return HttpResponse.json({ data: current })
  })
  const list = vi.fn(() =>
    HttpResponse.json({ data: [coordinator], meta: { total_items: 1 } })
  )
  setAccessToken("synthetic-staff-access")
  server.use(
    http.get(`${origin}/auth/me`, () =>
      HttpResponse.json({
        data: {
          id: "reviewer",
          permissions: [
            "coordinators.assignments.read",
            "coordinators.assignments.manage",
          ],
        },
      })
    ),
    http.get(`${origin}/admin/coordinators`, list),
    http.get(`${origin}/admin/coordinators/person`, () =>
      HttpResponse.json({
        data: {
          user: coordinator,
          roles: [],
          organization_assignments: [
            current,
            other,
            { ...current, id: "historical", is_active: false },
          ],
          administrative_area_assignments: [],
        },
      })
    ),
    http.get(`${origin}/organizations/school`, () =>
      HttpResponse.json({ data: { id: "school", name: "Community School" } })
    ),
    http.get(`${origin}/organizations/centre`, () =>
      HttpResponse.json({ data: { id: "centre", name: "Youth Centre" } })
    ),
    http.post(
      `${origin}/admin/organization-coordinator-assignments/current/deactivate`,
      deactivate
    )
  )

  renderWithProviders(<CoordinatorsPage />)
  const table = await screen.findByRole("table")
  const actions = within(table).getByRole("button", {
    name: "Actions for Pema Dorji",
  })
  actions.focus()
  await user.keyboard("{Enter}")
  await user.click(
    await screen.findByRole("menuitem", { name: "End assignment" })
  )
  const dialog = within(await screen.findByRole("alertdialog"))
  const confirm = dialog.getByRole("button", { name: "End Assignment" })
  expect(confirm).toBeDisabled()
  await user.click(
    await dialog.findByRole("radio", { name: /Community School/ })
  )
  expect(dialog.getAllByRole("radio")).toHaveLength(2)
  expect(deactivate).not.toHaveBeenCalled()
  await user.click(confirm)
  await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull())
  expect(deactivate).toHaveBeenCalledTimes(1)
  expect(list).toHaveBeenCalledTimes(2)
})

it("filters the assignments by one number card at a time", async () => {
  const user = userEvent.setup()
  const origin = "https://api.vmis.test/api/v1"
  const lists: URLSearchParams[] = []
  const summaries: string[] = []
  setAccessToken("synthetic-staff-access")
  server.use(
    http.get(`${origin}/auth/me`, () =>
      HttpResponse.json({
        data: { id: "staff", permissions: ["coordinators.assignments.read"] },
      })
    ),
    http.get(`${origin}/admin/coordinators/summary`, ({ request }) => {
      summaries.push(new URL(request.url).search)
      return HttpResponse.json({
        data: { INACTIVE: 1, ORGANIZATION: 12, ADMINISTRATIVE_AREA: 3 },
      })
    }),
    http.get(`${origin}/admin/coordinators`, ({ request }) => {
      lists.push(new URL(request.url).searchParams)
      return HttpResponse.json({ data: [], meta: { total_items: 0 } })
    }),
    http.get(`${origin}/locations/countries`, () =>
      HttpResponse.json({ data: [], meta: { total_items: 0 } })
    )
  )
  renderWithProviders(<CoordinatorsPage />)
  const group = await screen.findByRole("group", {
    name: "Coordinators by account and type",
  })
  const cards = within(group).getAllByRole("button")
  await waitFor(() => expect(cards[1]).toHaveTextContent("12"))
  expect(cards.map((card) => card.textContent)).toEqual([
    "Inactive accounts1",
    "Cluster Coordinators12",
    "Dzongkhag Coordinators3",
  ])

  await user.click(cards[0])
  await waitFor(() =>
    expect(lists.at(-1)?.get("account_status")).toBe("INACTIVE")
  )
  // The card, and the menu that now names the same choice.
  expect(
    screen.getAllByRole("button", { name: /Inactive accounts/ })
  ).toHaveLength(2)
  await user.click(cards[1])
  await waitFor(() =>
    expect(lists.at(-1)?.get("assignment_type")).toBe("ORGANIZATION")
  )
  expect(lists.at(-1)?.has("account_status")).toBe(false)
  expect(cards.map((card) => card.getAttribute("aria-pressed"))).toEqual([
    "false",
    "true",
    "false",
  ])
  await user.click(cards[1])
  await waitFor(() => expect(lists.at(-1)?.has("assignment_type")).toBe(false))
  // The numbers follow the kind of assignment that the list shows.
  expect(new Set(summaries)).toEqual(new Set(["?active=true"]))
})
