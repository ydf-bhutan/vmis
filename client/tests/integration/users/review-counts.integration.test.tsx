import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import type { ReactElement } from "react"
import { beforeEach, describe, expect, it, vi } from "vitest"

import { setAccessToken } from "@/features/auth/lib/access-token"
import { CoordinatorApplicationsPage } from "@/features/coordinators/pages/coordinator-applications-page"
import { CertificateRequestsPage } from "@/features/events/pages/certificate-requests-page"
import { MembershipsPage } from "@/features/organization-memberships/pages/memberships-page"
import { OrganizationsPage } from "@/features/organizations/pages/organizations-page"
import { OrganizationRequestsPage } from "@/features/organization-requests/pages/organization-requests-page"
import { PortfolioRecordsPage } from "@/features/portfolio-records/pages/records-page"
import { TestimonialsPage } from "@/features/testimonials/pages/testimonials-page"
import { VolunteerConsentsPage } from "@/features/volunteer-consents/pages/volunteer-consents-page"
import { VolunteerApplicationsPage } from "@/features/volunteers/pages/volunteer-applications-page"
import { server } from "@/tests/mocks/server"
import { renderWithProviders } from "@/tests/render"

vi.mock("next/navigation", async (importOriginal) => ({
  ...(await importOriginal<typeof import("next/navigation")>()),
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
  usePathname: () => "/dashboard",
  useParams: () => ({}),
  useSearchParams: () => new URLSearchParams(),
}))

const origin = "https://api.vmis.test/api/v1"
const review = ["Awaiting review", "Changes requested", "Approved", "Rejected"]
type Page = {
  name: string
  page: ReactElement
  path: string
  permission: string
  cards: string[]
  /** The second card, and the filter it sets. */
  second: [parameter: string, value: string]
  /** The filter of the list after pressing that card again. */
  cleared: string | null
}
const pages: Page[] = [
  {
    name: "Membership Requests",
    page: <MembershipsPage />,
    path: "/coordinator/organization-memberships",
    permission: "organizations.memberships.read_scoped",
    cards: ["Awaiting review", "Changes requested", "Active", "Rejected"],
    second: ["status", "REVISION_REQUIRED"],
    cleared: "PENDING",
  },
  {
    name: "Organization / Institution Requests",
    page: <OrganizationRequestsPage />,
    path: "/admin/organization-registration-requests",
    permission: "organizations.requests.read_all",
    cards: review,
    second: ["status", "REVISION_REQUIRED"],
    cleared: null,
  },
  {
    name: "Coordinator Applications",
    page: <CoordinatorApplicationsPage />,
    path: "/admin/coordinator-applications",
    permission: "coordinators.applications.read_all",
    cards: review,
    second: ["review_status", "REVISION_REQUIRED"],
    cleared: null,
  },
  {
    name: "Volunteer Applications",
    page: <VolunteerApplicationsPage />,
    path: "/admin/volunteer-applications",
    permission: "volunteers.applications_review",
    cards: ["Awaiting review", "Approved", "Rejected"],
    second: ["status", "APPROVED"],
    cleared: "PENDING",
  },
  {
    name: "Consent Verification",
    page: <VolunteerConsentsPage />,
    path: "/admin/volunteer-consents",
    permission: "volunteers.consents.read_all",
    cards: ["Awaiting review", "Changes requested", "Verified", "Rejected"],
    second: ["status", "REVISION_REQUIRED"],
    cleared: null,
  },
  {
    name: "Skills & Achievements",
    page: <PortfolioRecordsPage staff />,
    path: "/portfolio-records",
    permission: "portfolio_records.read_all",
    cards: review,
    second: ["status", "REVISION_REQUIRED"],
    cleared: null,
  },
  {
    name: "Certificate Requests",
    page: <CertificateRequestsPage />,
    path: "/events/certificate-requests",
    permission: "certificates.review_events",
    cards: [
      "Awaiting review",
      "Issuance needs attention",
      "Issued",
      "Rejected",
    ],
    second: ["status", "FAILED"],
    cleared: null,
  },
  {
    name: "Organizations / Institutions",
    page: <OrganizationsPage />,
    path: "/admin/organizations",
    permission: "organizations.read",
    cards: ["Active", "Suspended", "Archived"],
    second: ["status", "SUSPENDED"],
    cleared: null,
  },
  {
    name: "Testimonials",
    page: <TestimonialsPage />,
    path: "/admin/testimonials",
    permission: "testimonials.read_all",
    cards: ["Awaiting review", "Published", "Unpublished", "Rejected"],
    second: ["status", "PUBLISHED"],
    cleared: null,
  },
]
const everything = {
  PENDING: 1,
  REVISION_REQUIRED: 2,
  FAILED: 2,
  APPROVED: 3,
  ACTIVE: 3,
  VERIFIED: 3,
  ISSUED: 3,
  PUBLISHED: 3,
  UNPUBLISHED: 4,
  SUSPENDED: 2,
  ARCHIVED: 1234,
  REJECTED: 1234,
}
const numbers: Record<string, string> = {
  "Awaiting review": "1",
  "Changes requested": "2",
  "Issuance needs attention": "2",
  Approved: "3",
  Active: "3",
  Verified: "3",
  Issued: "3",
  Published: "3",
  Unpublished: "4",
  Suspended: "2",
  Archived: "1,234",
  Rejected: "1,234",
}

function serve(page: Page, summary: () => Response) {
  const lists: URLSearchParams[] = []
  const summaries: URLSearchParams[] = []
  server.use(
    http.get(`${origin}/auth/me`, () =>
      HttpResponse.json({
        data: { id: "reviewer", permissions: [page.permission] },
      })
    ),
    http.get(`${origin}${page.path}/summary`, ({ request }) => {
      summaries.push(new URL(request.url).searchParams)
      return summary()
    }),
    http.get(`${origin}${page.path}`, ({ request }) => {
      lists.push(new URL(request.url).searchParams)
      return HttpResponse.json({
        data: [],
        meta: { page: 1, page_size: 20, total_items: 0, total_pages: 0 },
      })
    }),
    http.get(`${origin}/*`, () =>
      HttpResponse.json({
        data: [],
        meta: { page: 1, page_size: 20, total_items: 0, total_pages: 0 },
      })
    )
  )
  return { lists, summaries }
}

beforeEach(() => setAccessToken("synthetic-access"))

describe.each(pages)("$name", (page) => {
  it("filters the list by a card, and clears it again", async () => {
    const { lists, summaries } = serve(page, () =>
      HttpResponse.json({ data: everything })
    )
    const user = userEvent.setup()
    renderWithProviders(page.page)
    const group = await screen.findByRole("group", { name: /by status/ })
    const cards = within(group).getAllByRole("button")
    await waitFor(() => expect(cards.at(-1)).toHaveTextContent("1,234"))
    expect(cards.map((card) => card.textContent)).toEqual(
      page.cards.map((label) => `${label}${numbers[label]}`)
    )

    const [parameter, value] = page.second
    await user.click(cards[1])
    await waitFor(() => expect(lists.at(-1)?.get(parameter)).toBe(value))
    expect(cards[1]).toHaveAttribute("aria-pressed", "true")
    // The filter menu names the same choice.
    const menus = [
      ...screen.getAllByRole("button"),
      ...screen.queryAllByRole("combobox"),
    ].filter((menu) => menu.hasAttribute("aria-haspopup"))
    expect(
      menus.some((menu) => menu.textContent?.includes(page.cards[1]))
    ).toBe(true)
    await user.click(cards[1])
    await waitFor(() => expect(lists.at(-1)?.get(parameter)).toBe(page.cleared))
    expect(cards[1]).toHaveAttribute("aria-pressed", "false")

    // The numbers describe the whole page, and Refresh updates them.
    expect(summaries.every((query) => !query.has(parameter))).toBe(true)
    const before = summaries.length
    await user.click(screen.getByRole("button", { name: /^Refresh/ }))
    await waitFor(() => expect(summaries.length).toBeGreaterThan(before))
  })

  it("shows the list when the numbers cannot be loaded", async () => {
    const { lists } = serve(page, () =>
      HttpResponse.json({ detail: "No" }, { status: 400 })
    )
    renderWithProviders(page.page)
    const group = await screen.findByRole("group", { name: /by status/ })
    await waitFor(() =>
      expect(within(group).getAllByText("—")).toHaveLength(page.cards.length)
    )
    expect(lists.length).toBeGreaterThan(0)
  })

  it("has no cards when there is nothing to review", async () => {
    serve(page, () =>
      HttpResponse.json({
        data: Object.fromEntries(
          Object.keys(everything).map((status) => [status, 0])
        ),
      })
    )
    renderWithProviders(page.page)
    await waitFor(() =>
      expect(screen.queryByRole("group", { name: /by status/ })).toBeNull()
    )
    expect(
      await screen.findByRole("button", { name: /^Refresh/ })
    ).toBeInTheDocument()
  })
})

it("keeps coordinators, who only see active ones, without cards", async () => {
  const { lists, summaries } = serve(
    {
      ...pages.find(({ path }) => path === "/admin/organizations")!,
      permission: "organizations.read_scoped",
    },
    () => HttpResponse.json({ data: everything })
  )
  renderWithProviders(<OrganizationsPage />)
  await waitFor(() => expect(lists.length).toBeGreaterThan(0))
  expect(screen.queryByRole("group", { name: /by status/ })).toBeNull()
  expect(summaries).toHaveLength(0)
})
