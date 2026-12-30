import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { VolunteersPage } from "@/features/volunteers/pages/volunteers-page"
import {
  CoordinatorsPage,
  OrganizationAssignments,
} from "@/features/coordinators/pages/coordinators-page"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"

const navigation = vi.hoisted(() => ({
  pathname: "/dashboard/volunteers/person",
  push: vi.fn(),
}))
vi.mock("next/navigation", () => ({
  useRouter: () => navigation,
  usePathname: () => navigation.pathname,
  useParams: () => ({ id: "person" }),
}))
const origin = "https://api.vmis.test/api/v1"
const paged = {
  data: [],
  meta: {
    page: 1,
    page_size: 20,
    total_items: 0,
    total_pages: 1,
    has_next: false,
    has_previous: false,
  },
}
let permissions: string[]
let failPortfolio: boolean
let avatarRequests: string[]
const account = {
  id: "person",
  username: "pema",
  full_name: "Pema Dorji",
  email: "pema@example.test",
  avatar_file_id: "avatar",
  status: "ACTIVE",
  permissions: [],
}
const portfolio = {
  account,
  roles: [{ id: "volunteer", code: "VOLUNTEER", name: "Volunteer" }],
  profile: {
    date_of_birth: null,
    gender: null,
    phone: null,
    marital_status: null,
    bio: "Supporting my community.",
    address_text: null,
  },
  participation: {
    qualification: "Degree",
    education_details: null,
  },
  country: null,
  location_path: [],
  membership: {
    organization_name: "Community School",
    status: "ACTIVE",
    organization_id: "school",
  },
  eligibility: {
    eligible_for_participation: false,
    consent_required: true,
    consent_status: null,
    organization_membership_status: "ACTIVE",
    blocking_reasons: ["CONSENT_REQUIRED"],
  },
  organization_assignments: [
    {
      id: "assignment",
      scope_name: "Community School",
      is_current: true,
      started_at: "2026-01-01T00:00:00Z",
    },
  ],
  administrative_area_assignments: [],
}
const assignment = {
  id: "assignment",
  user_id: "person",
  people: { person: "Pema Dorji" },
  organization_id: "school",
  administrative_area_id: null,
  is_active: true,
  started_at: "2026-01-01T00:00:00Z",
  ended_at: null,
  source: "MANUAL",
  assigned_by_user_id: null,
  source_application_id: null,
}
beforeEach(() => {
  setAccessToken("synthetic-staff-access")
  navigation.push.mockClear()
  permissions = [
    "volunteers.read_scoped",
    "volunteers.consents.read_scoped",
    "coordinators.assignments.read",
    "coordinators.assignments.manage",
  ]
  failPortfolio = false
  avatarRequests = []
  server.use(
    http.get(`${origin}/locations/countries`, () =>
      HttpResponse.json({
        data: [{ id: "bhutan", name: "Bhutan", is_bhutan: true }],
        meta: { ...paged.meta, total_items: 1 },
      })
    ),
    http.get(`${origin}/auth/me`, () =>
      HttpResponse.json({ data: { id: "viewer", permissions } })
    ),
    http.get(`${origin}/coordinator/volunteers`, () =>
      HttpResponse.json(paged)
    ),
    http.get(`${origin}/admin/coordinators`, () => HttpResponse.json(paged)),
    http.get(`${origin}/admin/:kind/:id/portfolio`, () =>
      failPortfolio
        ? HttpResponse.json(
            { detail: "Portfolio unavailable" },
            { status: 503 }
          )
        : HttpResponse.json({ data: portfolio })
    ),
    http.get(`${origin}/admin/coordinators/:id`, () =>
      HttpResponse.json({
        data: {
          user: {
            id: "person",
            username: "pema",
            email: "pema@example.test",
            avatar_file_id: "avatar",
          },
          roles: ["CLUSTER_COORDINATOR"],
          organization_assignments: [assignment],
          administrative_area_assignments: [],
        },
      })
    ),
    http.get(`${origin}/organizations/:id`, () =>
      HttpResponse.json({ data: { id: "school", name: "Community School" } })
    ),
    http.get(`${origin}/:mode/:kind/:id/avatar-url`, ({ request }) => {
      avatarRequests.push(new URL(request.url).pathname)
      return HttpResponse.json({
        data: {
          file_id: "avatar",
          download_url: "https://storage.example.test/photo.png",
          expires_at: new Date(Date.now() + 10 * 60_000).toISOString(),
        },
      })
    })
  )
})

describe("Staff portfolio pages", () => {
  it("shows the service summary first and distinguishes participation from coordinator contributions", async () => {
    navigation.pathname = "/dashboard/volunteers/person"
    permissions = ["volunteers.read_scoped", "hours.read_others", "events.read"]
    server.use(
      http.get(`${origin}/admin/:kind/:id/portfolio`, () =>
        HttpResponse.json({
          data: {
            ...portfolio,
            volunteer_hours: {
              verified: 2,
              pending: 1,
              coordinator: 3,
              combined: 4,
            },
          },
        })
      ),
      http.get(`${origin}/admin/:kind/:id/event-experience`, ({ request }) => {
        const kind = new URL(request.url).searchParams.get("kind")
        return HttpResponse.json({
          ...paged,
          data: [
            {
              event_id: "event",
              title: "Community event",
              start_at: "2026-11-01T04:00:00Z",
              timezone_name: "Asia/Thimphu",
              event_status: "COMPLETED",
              registration_status: "REGISTERED",
              attendance_status: "PRESENT",
              attendance_review_required: false,
              hours_status: "VERIFIED",
              contribution_status: kind === "coordinated" ? "PENDING" : null,
              verified_hours: kind === "coordinated" ? null : "2",
            },
          ],
        })
      })
    )
    renderWithProviders(<VolunteersPage />)
    expect(
      await screen.findByRole("heading", { name: "Service hours" })
    ).toBeVisible()
    expect(
      await screen.findByRole("link", { name: /Community event/ })
    ).toBeVisible()
    expect(screen.getByText("Attended")).toBeVisible()
    await userEvent.click(screen.getByRole("tab", { name: "Coordinated" }))
    expect(await screen.findByText("Pending")).toBeVisible()
    expect(
      screen.getByText(
        "Shows events you manage. Other event experience may not be visible."
      )
    ).toBeVisible()
  })
  it("shows an Organization / Institution coordinator and retains the end-assignment confirmation", async () => {
    permissions = [
      "coordinators.assignments.read",
      "coordinators.assignments.manage",
      "users.read",
    ]
    server.use(
      http.get(`${origin}/admin/organizations/school/coordinators`, () =>
        HttpResponse.json({
          data: [assignment],
          meta: { ...paged.meta, total_items: 1 },
        })
      ),
      http.get(`${origin}/users/person`, () =>
        HttpResponse.json({
          data: {
            ...account,
            first_name: "Pema",
            last_name: "Dorji",
            roles: [],
            invitation_status: "ACCEPTED",
            email_verified_at: null,
            last_login_at: null,
            created_at: "2026-01-01T00:00:00Z",
            updated_at: "2026-01-01T00:00:00Z",
          },
        })
      )
    )
    renderWithProviders(<OrganizationAssignments organizationId="school" />)
    expect(await screen.findByText("Pema Dorji")).toBeVisible()
    expect(screen.getByText("Cluster Coordinator")).toBeVisible()
    expect(screen.getByText("Active")).toBeVisible()
    await userEvent
      .setup()
      .click(screen.getByRole("button", { name: "End Assignment" }))
    expect(
      within(screen.getByRole("alertdialog")).getByText(
        /its history is preserved/
      )
    ).toBeVisible()
  })

  it("shows the volunteer profile and permission-gated consent using the scoped avatar", async () => {
    navigation.pathname = "/dashboard/volunteers/person"
    renderWithProviders(<VolunteersPage />)
    expect(
      await screen.findByRole("heading", { name: "Pema Dorji" })
    ).toBeVisible()
    expect(
      screen.getByRole("heading", { name: "Personal details" })
    ).toBeVisible()
    expect(screen.getByText("Supporting my community.")).toBeVisible()
    expect(screen.getAllByText("Community School")[0]).toBeVisible()
    expect(screen.getByRole("link", { name: "View Consent" })).toHaveAttribute(
      "href",
      "/dashboard/volunteer-consents?volunteer_search=pema"
    )
    await waitFor(() =>
      expect(avatarRequests).toContain(
        "/api/v1/coordinator/volunteers/person/avatar-url"
      )
    )
  })
  it("shows coordinator assignment controls without duplicating the appointment summary", async () => {
    navigation.pathname = "/dashboard/coordinators/person"
    renderWithProviders(<CoordinatorsPage />)
    expect(
      await screen.findByRole("heading", { name: "Pema Dorji" })
    ).toBeVisible()
    expect(
      screen.getByRole("heading", { name: "Current assignments" })
    ).toBeVisible()
    expect(
      screen.queryByRole("heading", { name: "Coordinator appointments" })
    ).not.toBeInTheDocument()
    const user = userEvent.setup()
    await user.click(
      await screen.findByRole("button", { name: "End Assignment" })
    )
    expect(
      within(screen.getByRole("alertdialog")).getByText(
        /its history is preserved/
      )
    ).toBeVisible()
    await waitFor(() =>
      expect(avatarRequests).toContain(
        "/api/v1/admin/coordinators/person/avatar-url"
      )
    )
  })
  it("separates past assignments from current assignments", async () => {
    navigation.pathname = "/dashboard/coordinators/person"
    server.use(
      http.get(`${origin}/admin/coordinators/:id`, () =>
        HttpResponse.json({
          data: {
            user: {
              id: "person",
              username: "pema",
              email: "pema@example.test",
            },
            roles: ["CLUSTER_COORDINATOR"],
            organization_assignments: [
              assignment,
              {
                ...assignment,
                id: "past-assignment",
                is_active: false,
                started_at: "2025-01-01T00:00:00Z",
                ended_at: "2025-12-01T00:00:00Z",
              },
            ],
            administrative_area_assignments: [],
          },
        })
      )
    )
    renderWithProviders(<CoordinatorsPage />)
    await screen.findByRole("heading", { name: "Pema Dorji" })
    const current = await screen.findByRole("region", {
      name: "Coordinator assignments",
    })
    expect(
      within(current).getByRole("button", { name: "End Assignment" })
    ).toBeVisible()
    await userEvent.click(
      within(current).getByRole("button", { name: "Past assignments (1)" })
    )
    const history = await within(current).findByRole("list")
    expect(within(history).getByText("Ended")).toBeVisible()
    expect(
      within(history).queryByRole("button", {
        name: "End Assignment",
      })
    ).not.toBeInTheDocument()
  })
  it("does not expose the consent link without consent access", async () => {
    navigation.pathname = "/dashboard/volunteers/person"
    permissions = ["volunteers.read_scoped"]
    renderWithProviders(<VolunteersPage />)
    expect(
      await screen.findByRole("heading", { name: "Pema Dorji" })
    ).toBeVisible()
    expect(
      screen.queryByRole("link", { name: "View Consent" })
    ).not.toBeInTheDocument()
  })
  it("keeps coordinator assignments visible and allows portfolio retry after a failure", async () => {
    navigation.pathname = "/dashboard/coordinators/person"
    failPortfolio = true
    renderWithProviders(<CoordinatorsPage />)
    expect(await screen.findByText("Portfolio unavailable")).toBeVisible()
    expect(screen.getByRole("heading", { name: "pema" })).toBeVisible()
    expect(screen.getByRole("button", { name: "End Assignment" })).toBeVisible()
    failPortfolio = false
    await userEvent
      .setup()
      .click(screen.getByRole("button", { name: "Try again" }))
    expect(
      await screen.findByRole("heading", { name: "Pema Dorji" })
    ).toBeVisible()
  })
})

it.each([
  ["volunteers", <VolunteersPage key="volunteers" />],
  ["coordinators", <CoordinatorsPage key="coordinators" />],
])("links %s profiles to the account only when allowed", async (kind, view) => {
  navigation.pathname = `/dashboard/${kind}/person`
  let allowed = true
  server.use(
    http.get(`${origin}/admin/:kind/:id/portfolio`, () =>
      HttpResponse.json({ data: { ...portfolio, can_view_account: allowed } })
    )
  )
  const { unmount } = renderWithProviders(view)
  expect(
    await screen.findByRole("link", { name: "Manage account" })
  ).toHaveAttribute("href", "/dashboard/users/person")
  unmount()
  allowed = false
  renderWithProviders(view)
  await screen.findByRole("heading", { name: "Pema Dorji" })
  expect(
    screen.queryByRole("link", { name: "Manage account" })
  ).not.toBeInTheDocument()
})
