import { screen, waitFor } from "@testing-library/react"
import { http, HttpResponse } from "msw/http"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { useNavigation } from "@/features/dashboard/hooks/use-navigation"
import { PortfolioRecordsPage } from "@/features/portfolio-records/pages/records-page"
import { ProfilePage } from "@/features/portfolios/pages/profile-page"
import { CoordinatorApplicationEditorPage } from "@/features/registration/pages/coordinator-application-editor-page"
import { MyCoordinatorApplicationsPage } from "@/features/registration/pages/my-coordinator-applications-page"
import { server } from "@/tests/mocks/server"
import { renderWithProviders } from "@/tests/render"

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
  usePathname: () => "/dashboard/profile",
}))

const origin = "https://api.vmis.test/api/v1"
const ownSkills = "portfolio_records.manage_own"
const emptyPage = {
  data: [],
  meta: { page: 1, page_size: 20, total_items: 0, total_pages: 1 },
}

type Options = { permissions?: string[]; account?: object; portfolio?: object }

function signIn(
  role: string,
  { permissions = [], account = {}, portfolio = {} }: Options = {}
) {
  const identity = {
    id: "person",
    email: "person@example.test",
    username: "person",
    full_name: "Pema Dorji",
    status: "ACTIVE",
    role_codes: [role],
    permissions: ["profile.read", "profile.update", ...permissions],
    ...account,
  }
  server.use(
    http.get(`${origin}/auth/me`, () => HttpResponse.json({ data: identity })),
    http.get(`${origin}/me/portfolio`, () =>
      HttpResponse.json({
        data: {
          account: identity,
          roles: [{ id: role, code: role, name: role }],
          profile: { first_name: "Pema", last_name: "Dorji" },
          participation: null,
          country: null,
          location_path: [],
          membership: null,
          eligibility: {
            email_verified: true,
            volunteer_role: false,
            consent_required: false,
            blocking_reasons: [],
          },
          organization_assignments: [],
          administrative_area_assignments: [],
          profile_records: [],
          approved_records: [],
          ...portfolio,
        },
      })
    )
  )
}

beforeEach(() => {
  setAccessToken("synthetic-access")
  server.use(
    http.get(`${origin}/events/certificates/me`, () =>
      HttpResponse.json(emptyPage)
    ),
    http.get(`${origin}/locations/countries`, () =>
      HttpResponse.json({ data: [], meta: { has_next: false } })
    ),
    http.get(`${origin}/me/coordinator-applications`, () =>
      HttpResponse.json(emptyPage)
    ),
    http.get(`${origin}/me/coordinator-application-drafts`, () =>
      HttpResponse.json({ data: [] })
    )
  )
})

function Menu() {
  const { groups, isLoading } = useNavigation()
  if (isLoading) return null
  const own = groups.find((group) => group.id === "my-activities")
  return (
    <p>Menu: {own ? own.items.map((item) => item.label).join(", ") : "none"}</p>
  )
}

describe("My activities menu", () => {
  it.each<[string, string, Options, string]>([
    ["an administrator with nothing of their own", "ADMIN", {}, "none"],
    [
      "an administrator who belongs to an organization",
      "ADMIN",
      { account: { has_own_organizations: true } },
      "My Organizations / Institutions",
    ],
    [
      "an administrator given the skills permission",
      "ADMIN",
      { permissions: [ownSkills] },
      "My Skills & Achievements",
    ],
    [
      "a volunteer",
      "VOLUNTEER",
      { permissions: [ownSkills], account: { has_own_organizations: null } },
      "My Organizations / Institutions, My coordinator applications, My Skills & Achievements",
    ],
  ])("suits %s", async (_, role, options, expected) => {
    signIn(role, {
      ...options,
      account: { has_own_organizations: false, ...options.account },
    })
    renderWithProviders(<Menu />)
    expect(await screen.findByText(`Menu: ${expected}`)).toBeVisible()
  })
})

describe("my profile", () => {
  const headings = ["Skills & achievements", "Organizations / Institutions"]

  it("leaves out sections an administrator does not use", async () => {
    signIn("ADMIN")
    renderWithProviders(<ProfilePage />)
    expect(
      await screen.findByRole("heading", { name: "My certificates" })
    ).toBeVisible()
    for (const name of headings)
      expect(screen.queryByRole("heading", { name })).toBeNull()
  })

  it("keeps an administrator's membership without the application link", async () => {
    signIn("ADMIN", {
      portfolio: {
        membership: {
          organization_id: "school",
          organization_name: "Community school",
          status: "ACTIVE",
        },
      },
    })
    renderWithProviders(<ProfilePage />)
    expect(await screen.findByText("Community school")).toBeVisible()
    expect(
      screen.queryByRole("link", { name: /coordinator applications/ })
    ).toBeNull()
  })

  it("shows both sections to other roles", async () => {
    signIn("USER", { permissions: [ownSkills] })
    renderWithProviders(<ProfilePage />)
    for (const name of headings)
      expect(await screen.findByRole("heading", { name })).toBeVisible()
  })
})

describe("pages opened by their link", () => {
  it("refuses own skills without the permission", async () => {
    signIn("ADMIN")
    renderWithProviders(<PortfolioRecordsPage />)
    expect(
      await screen.findByText("You don't have access to this page")
    ).toBeVisible()
  })

  it("explains why an administrator cannot apply as a coordinator", async () => {
    signIn("ADMIN")
    const title = "Administrators can't apply as coordinators"
    const list = renderWithProviders(<MyCoordinatorApplicationsPage />)
    expect(await screen.findByRole("heading", { name: title })).toBeVisible()
    expect(
      screen.queryByRole("button", { name: "Apply as a coordinator" })
    ).toBeNull()
    list.unmount()

    renderWithProviders(<CoordinatorApplicationEditorPage kind="cluster" />)
    expect(await screen.findByRole("heading", { name: title })).toBeVisible()
    await waitFor(() => expect(screen.queryByRole("textbox")).toBeNull())
  })
})
