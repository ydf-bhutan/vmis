import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { beforeEach, expect, it, vi } from "vitest"
import { MembershipsPage } from "@/features/organization-memberships/pages/memberships-page"
import { MembershipDetails } from "@/features/organization-memberships/pages/membership-review-page"
import { VolunteersPage } from "@/features/volunteers/pages/volunteers-page"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn() }),
  usePathname: () => "/dashboard/organization-memberships",
  useParams: () => ({}),
}))
const origin = "https://api.vmis.test/api/v1"
const permissions = [
  "organizations.memberships.read_scoped",
  "organizations.memberships.review",
  "organizations.read_scoped",
  "volunteers.read_scoped",
]
const meta = {
  page: 1,
  page_size: 20,
  total_items: 0,
  total_pages: 1,
  has_next: false,
  has_previous: false,
}
const record = {
  id: "membership",
  user_id: "member",
  organization_id: "school",
  organization_name: "Community School",
  applicant_name: "Pema",
  applicant_email: null,
  status: "ACTIVE",
  version: 2,
  created_at: "2026-01-01T00:00:00Z",
  joined_at: "2026-01-01T00:00:00Z",
  review_comment: null,
  avatar_file_id: null,
  applicant: null,
  consent: null,
  consent_required: false,
  can_review: false,
  can_remove: true,
  actions: [],
}

beforeEach(() => {
  setAccessToken("synthetic-staff-access")
  server.use(
    http.get(`${origin}/locations/countries`, () =>
      HttpResponse.json({
        data: [{ id: "bhutan", name: "Bhutan", is_bhutan: true }],
        meta: { ...meta, total_items: 1 },
      })
    ),
    http.get(`${origin}/auth/me`, () =>
      HttpResponse.json({ data: { id: "coordinator", permissions } })
    )
  )
})

it("filters the volunteer directory to the selected Organization / Institution", async () => {
  let requestUrl = ""
  server.use(
    http.get(`${origin}/coordinator/volunteers`, ({ request }) => {
      requestUrl = request.url
      return HttpResponse.json({ data: [], meta })
    })
  )
  renderWithProviders(
    <VolunteersPage
      organizationId="school"
      organizationName="Community School"
    />
  )
  expect(
    await screen.findByText(/Active volunteer members of Community School/)
  ).toBeVisible()
  await waitFor(() =>
    expect(new URL(requestUrl).searchParams.get("organization_id")).toBe(
      "school"
    )
  )
  expect(
    screen.getByRole("link", { name: "Manage memberships and requests" })
  ).toHaveAttribute(
    "href",
    "/dashboard/organization-memberships?organization_id=school&organization_name=Community+School"
  )
})

it("marks only the signed-in volunteer as You", async () => {
  server.use(
    http.get(`${origin}/coordinator/volunteers`, () =>
      HttpResponse.json({
        data: [
          {
            user_id: "coordinator",
            username: "pema",
            first_name: "Pema",
            middle_name: null,
            last_name: null,
            account_status: "ACTIVE",
          },
          {
            user_id: "another",
            username: "sonam",
            first_name: "Sonam",
            middle_name: null,
            last_name: null,
            account_status: "ACTIVE",
          },
        ],
        meta: { ...meta, total_items: 2 },
      })
    )
  )
  renderWithProviders(<VolunteersPage />)
  const table = await screen.findByRole("table")
  expect(within(table).getAllByText("You")).toHaveLength(1)
  expect(within(table).getByText("You").closest("tr")).toHaveTextContent("Pema")
})

it("opens the assigned organization's active member list", async () => {
  let requestUrl = ""
  server.use(
    http.get(
      `${origin}/coordinator/organization-memberships`,
      ({ request }) => {
        requestUrl = request.url
        return HttpResponse.json({
          data: [record],
          meta: { ...meta, total_items: 1 },
        })
      }
    )
  )
  renderWithProviders(
    <MembershipsPage
      organizationId="school"
      organizationName="Community School"
    />
  )
  expect((await screen.findAllByText("Pema"))[0]).toBeVisible()
  await waitFor(() => {
    expect(new URL(requestUrl).searchParams.get("organization_id")).toBe(
      "school"
    )
    expect(new URL(requestUrl).searchParams.get("status")).toBe("ACTIVE")
  })
})

it("requires confirmation before removing a member", async () => {
  server.use(
    http.get(`${origin}/coordinator/organization-memberships/membership`, () =>
      HttpResponse.json({ data: record })
    )
  )
  renderWithProviders(<MembershipDetails id="membership" onClose={() => {}} />)
  const user = userEvent.setup()
  await user.click(await screen.findByRole("button", { name: "Remove member" }))
  expect(
    within(screen.getByRole("alertdialog")).getByText(
      /membership history will be retained/i
    )
  ).toBeVisible()
})
