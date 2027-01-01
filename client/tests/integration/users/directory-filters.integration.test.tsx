import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { CoordinatorsPage } from "@/features/coordinators/pages/coordinators-page"
import { VolunteersPage } from "@/features/volunteers/pages/volunteers-page"
import { server } from "@/tests/mocks/server"
import { renderWithProviders } from "@/tests/render"

const navigation = vi.hoisted(() => ({
  pathname: "/dashboard/volunteers",
  push: vi.fn(),
}))
vi.mock("next/navigation", () => ({
  useRouter: () => navigation,
  usePathname: () => navigation.pathname,
  useParams: () => ({}),
}))
const origin = "https://api.vmis.test/api/v1"
const requests: URL[] = []
let permissions: string[]
const paged = {
  meta: {
    page: 1,
    page_size: 20,
    total_items: 40,
    total_pages: 2,
    has_next: true,
    has_previous: false,
  },
}

beforeEach(() => {
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    }
  )
  HTMLElement.prototype.scrollIntoView = vi.fn()
  requests.length = 0
  permissions = ["volunteers.read_scoped", "coordinators.assignments.read"]
  setAccessToken("synthetic-staff-access")
  server.use(
    http.get(`${origin}/locations/countries`, () =>
      HttpResponse.json({
        data: [{ id: "bhutan", name: "Bhutan", is_bhutan: true }],
        meta: { ...paged.meta, total_items: 1, has_next: false },
      })
    ),
    http.get(`${origin}/auth/me`, () =>
      HttpResponse.json({
        data: {
          id: "viewer",
          permissions,
        },
      })
    ),
    http.get(`${origin}/coordinator/volunteers`, ({ request }) => {
      requests.push(new URL(request.url))
      return HttpResponse.json({
        ...paged,
        data: [
          {
            user_id: "person",
            username: "pema",
            first_name: "Pema",
            last_name: "Dorji",
            account_status: "ACTIVE",
            avatar_file_id: null,
          },
        ],
      })
    }),
    http.get(`${origin}/admin/coordinators`, ({ request }) => {
      requests.push(new URL(request.url))
      return HttpResponse.json({
        ...paged,
        data: [
          {
            id: "person",
            username: "pema",
            full_name: "Pema Dorji",
            account_status: "ACTIVE",
          },
        ],
      })
    })
  )
})

describe("directory filters", () => {
  it("combines qualification, verified skill, age and verified hours and clears them", async () => {
    navigation.pathname = "/dashboard/volunteers"
    permissions.push("hours.read_others")
    server.use(
      http.get(`${origin}/public/qualifications`, () =>
        HttpResponse.json({
          data: [{ id: "qual", name: "Diploma" }],
          meta: {
            ...paged.meta,
            total_items: 1,
            total_pages: 1,
            has_next: false,
          },
        })
      ),
      http.get(`${origin}/lookups/skills`, () =>
        HttpResponse.json({
          data: [{ id: "skill", name: "First aid" }],
          meta: {
            ...paged.meta,
            total_items: 1,
            total_pages: 1,
            has_next: false,
          },
        })
      )
    )
    renderWithProviders(<VolunteersPage />)
    const user = userEvent.setup()
    await screen.findAllByText("Pema Dorji")
    await user.click(screen.getByRole("button", { name: "More filters" }))
    await user.click(
      screen.getByRole("combobox", { name: "Highest qualification" })
    )
    await user.click(await screen.findByRole("option", { name: "Diploma" }))
    await user.click(screen.getByRole("combobox", { name: "Verified skill" }))
    await user.click(await screen.findByRole("option", { name: "First aid" }))
    await user.type(
      screen.getByRole("spinbutton", { name: "Minimum age" }),
      "18"
    )
    await user.type(
      screen.getByRole("spinbutton", { name: "Maximum age" }),
      "30"
    )
    await user.type(
      screen.getByRole("spinbutton", { name: "Minimum hours" }),
      "5"
    )
    await user.type(
      screen.getByRole("spinbutton", { name: "Maximum hours" }),
      "20"
    )
    await waitFor(() => {
      const params = requests.at(-1)?.searchParams
      expect(params?.get("qualification_id")).toBe("qual")
      expect(params?.get("skill_id")).toBe("skill")
      expect(params?.get("min_age")).toBe("18")
      expect(params?.get("max_age")).toBe("30")
      expect(params?.get("min_hours")).toBe("5")
      expect(params?.get("max_hours")).toBe("20")
      expect(params?.get("country_id")).toBe("bhutan")
      expect(params?.get("page")).toBe("1")
    })
    await user.click(screen.getByRole("button", { name: "Clear filters" }))
    await waitFor(() => {
      const params = requests.at(-1)?.searchParams
      for (const key of [
        "qualification_id",
        "skill_id",
        "min_age",
        "max_age",
        "min_hours",
        "max_hours",
        "country_id",
      ])
        expect(params?.has(key)).toBe(false)
    })
  })

  it("does not show sensitive filters without the matching permissions", async () => {
    navigation.pathname = "/dashboard/volunteers"
    renderWithProviders(<VolunteersPage />)
    await screen.findAllByText("Pema Dorji")
    await userEvent
      .setup()
      .click(screen.getByRole("button", { name: "More filters" }))
    expect(
      screen.getByRole("combobox", { name: "Highest qualification" })
    ).toBeInTheDocument()
    expect(
      screen.getByRole("combobox", { name: "Verified skill" })
    ).toBeInTheDocument()
    expect(
      screen.queryByRole("spinbutton", { name: "Minimum hours" })
    ).not.toBeInTheDocument()
  })
  it("does not request an invalid age range", async () => {
    navigation.pathname = "/dashboard/volunteers"
    renderWithProviders(<VolunteersPage />)
    const user = userEvent.setup()
    await screen.findAllByText("Pema Dorji")
    await user.click(screen.getByRole("button", { name: "More filters" }))
    await user.type(
      screen.getByRole("spinbutton", { name: "Minimum age" }),
      "40"
    )
    await user.type(
      screen.getByRole("spinbutton", { name: "Maximum age" }),
      "20"
    )
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Minimum age cannot exceed maximum age"
    )
    expect(
      requests.some(
        (request) =>
          request.searchParams.get("min_age") === "40" &&
          request.searchParams.get("max_age") === "20"
      )
    ).toBe(false)
  })
  it("waits for the Bhutan default before loading volunteer results", async () => {
    navigation.pathname = "/dashboard/volunteers"
    let resolveCountries!: () => void
    const pending = new Promise<void>((resolve) => {
      resolveCountries = resolve
    })
    server.use(
      http.get(`${origin}/locations/countries`, async () => {
        await pending
        return HttpResponse.json({
          data: [{ id: "bhutan", name: "Bhutan", is_bhutan: true }],
          meta: { ...paged.meta, total_items: 1, has_next: false },
        })
      })
    )
    renderWithProviders(<VolunteersPage />)
    await screen.findByRole("heading", { name: "Volunteers" })
    expect(requests).toHaveLength(0)
    resolveCountries()
    await waitFor(() =>
      expect(requests.at(-1)?.searchParams.get("country_id")).toBe("bhutan")
    )
  })
  it("filters volunteers by account status, resets paging, and clears search and filters", async () => {
    navigation.pathname = "/dashboard/volunteers"
    renderWithProviders(<VolunteersPage />)
    expect((await screen.findAllByText("Pema Dorji")).length).toBeGreaterThan(0)
    expect(requests[0].searchParams.get("country_id")).toBe("bhutan")
    const user = userEvent.setup()
    await user.click(screen.getByRole("button", { name: "Go to next page" }))
    await waitFor(() =>
      expect(requests.at(-1)?.searchParams.get("page")).toBe("2")
    )
    await user.click(screen.getByRole("button", { name: "Account status" }))
    await user.click(
      await screen.findByRole("menuitemradio", { name: "Suspended" })
    )
    await waitFor(() =>
      expect(requests.at(-1)?.searchParams.get("account_status")).toBe(
        "SUSPENDED"
      )
    )
    expect(requests.at(-1)?.searchParams.get("page")).toBe("1")
    await user.type(
      screen.getByRole("textbox", { name: "Search volunteers" }),
      "pema"
    )
    await waitFor(() =>
      expect(requests.at(-1)?.searchParams.get("search")).toBe("pema")
    )
    await user.click(screen.getByRole("button", { name: "Clear filters" }))
    await waitFor(() =>
      expect(requests.at(-1)?.searchParams.has("account_status")).toBe(false)
    )
    await waitFor(() =>
      expect(requests.at(-1)?.searchParams.has("search")).toBe(false)
    )
  })

  it("combines coordinator type, assignment state, and account status", async () => {
    navigation.pathname = "/dashboard/coordinators"
    renderWithProviders(<CoordinatorsPage />)
    expect((await screen.findAllByText("Pema Dorji")).length).toBeGreaterThan(0)
    const user = userEvent.setup()
    await user.click(screen.getByRole("button", { name: "Coordinator type" }))
    await user.click(
      await screen.findByRole("menuitemradio", { name: "Cluster Coordinators" })
    )
    await user.click(screen.getByRole("button", { name: /^Assignment:/ }))
    await user.click(
      await screen.findByRole("menuitemradio", { name: "Ended assignments" })
    )
    await user.click(screen.getByRole("button", { name: "Account status" }))
    await user.click(
      await screen.findByRole("menuitemradio", { name: "Deactivated" })
    )
    await waitFor(() =>
      expect(requests.at(-1)?.searchParams.get("account_status")).toBe(
        "DEACTIVATED"
      )
    )
    expect(requests.at(-1)?.searchParams.get("assignment_type")).toBe(
      "ORGANIZATION"
    )
    expect(requests.at(-1)?.searchParams.get("active")).toBe("false")
    await user.click(screen.getByRole("button", { name: "Clear filters" }))
    await waitFor(() =>
      expect(requests.at(-1)?.searchParams.get("active")).toBe("true")
    )
    expect(requests.at(-1)?.searchParams.has("account_status")).toBe(false)
    expect(requests.at(-1)?.searchParams.has("assignment_type")).toBe(false)
  })

  it("lets scoped reviewers filter by an accessible Organization / Institution and current country", async () => {
    navigation.pathname = "/dashboard/volunteers"
    permissions.push("organizations.read_scoped")
    server.use(
      http.get(`${origin}/admin/organizations/options`, () =>
        HttpResponse.json({
          data: [{ id: "school", name: "Community School" }],
          meta: { ...paged.meta, total_items: 1, has_next: false },
        })
      ),
      http.get(`${origin}/locations/countries`, () =>
        HttpResponse.json({
          data: [
            { id: "bhutan", name: "Bhutan", is_bhutan: true },
            { id: "india", name: "India", is_bhutan: false },
          ],
          meta: { ...paged.meta, total_items: 1, has_next: false },
        })
      ),
      http.get(`${origin}/locations/countries/:id/types`, () =>
        HttpResponse.json({
          data: [
            {
              id: "district",
              country_id: "bhutan",
              code: "DZONGKHAG",
              name: "Dzongkhag",
              is_active: true,
            },
          ],
        })
      ),
      http.get(`${origin}/locations/search`, () =>
        HttpResponse.json({
          data: [
            {
              id: "thimphu",
              country_id: "bhutan",
              location_type_id: "district",
              name: "Thimphu",
              is_active: true,
            },
          ],
        })
      ),
      http.get(`${origin}/locations/thimphu/path`, () =>
        HttpResponse.json({
          data: {
            country: { name: "Bhutan" },
            locations: [{ id: "thimphu", name: "Thimphu" }],
          },
        })
      )
    )
    renderWithProviders(<VolunteersPage />)
    const user = userEvent.setup()
    await screen.findAllByText("Pema Dorji")
    await user.click(screen.getByRole("button", { name: "More filters" }))
    await user.click(
      await screen.findByRole("combobox", {
        name: "Organization / Institution",
      })
    )
    await user.click(
      await screen.findByRole("option", { name: "Community School" })
    )
    await waitFor(() =>
      expect(requests.at(-1)?.searchParams.get("organization_id")).toBe(
        "school"
      )
    )
    expect(requests.at(-1)?.searchParams.get("country_id")).toBe("bhutan")
    expect(
      screen.getByRole("combobox", { name: "Current country" })
    ).toHaveTextContent("Bhutan")
    await user.click(screen.getByRole("combobox", { name: "Current country" }))
    await user.click(await screen.findByRole("option", { name: "India" }))
    await waitFor(() =>
      expect(requests.at(-1)?.searchParams.get("country_id")).toBe("india")
    )
    await user.click(screen.getByRole("combobox", { name: "Current country" }))
    await user.click(
      await screen.findByRole("option", { name: "All countries" })
    )
    await waitFor(() =>
      expect(requests.at(-1)?.searchParams.has("country_id")).toBe(false)
    )
    expect(requests.at(-1)?.searchParams.get("organization_id")).toBe("school")
    await user.click(screen.getByRole("combobox", { name: "Current country" }))
    await user.click(await screen.findByRole("option", { name: "Bhutan" }))
    await waitFor(() =>
      expect(requests.at(-1)?.searchParams.get("country_id")).toBe("bhutan")
    )
    expect(requests.at(-1)?.searchParams.get("organization_id")).toBe("school")
    await user.click(screen.getByRole("combobox", { name: "Current location" }))
    await user.type(
      await screen.findByRole("combobox", { name: "Search locations" }),
      "Thimphu"
    )
    await user.click(await screen.findByRole("option", { name: /Thimphu/ }))
    await waitFor(() =>
      expect(requests.at(-1)?.searchParams.get("location_id")).toBe("thimphu")
    )
    await user.click(screen.getByRole("button", { name: "Clear filters" }))
    await waitFor(() =>
      expect(requests.at(-1)?.searchParams.has("country_id")).toBe(false)
    )
    expect(requests.at(-1)?.searchParams.has("organization_id")).toBe(false)
    expect(requests.at(-1)?.searchParams.has("location_id")).toBe(false)
  })

  it("offers scoped Organization / Institution filters for coordinator assignments", async () => {
    navigation.pathname = "/dashboard/coordinators"
    permissions.push("organizations.read_scoped")
    server.use(
      http.get(`${origin}/admin/organizations/options`, () =>
        HttpResponse.json({
          data: [{ id: "school", name: "Community School" }],
          meta: { ...paged.meta, total_items: 1, has_next: false },
        })
      )
    )
    renderWithProviders(<CoordinatorsPage />)
    const user = userEvent.setup()
    await screen.findAllByText("Pema Dorji")
    await user.click(screen.getByRole("button", { name: "Coordinator type" }))
    await user.click(
      await screen.findByRole("menuitemradio", { name: "Cluster Coordinators" })
    )
    await user.click(screen.getByRole("button", { name: "More filters" }))
    await user.click(
      await screen.findByRole("combobox", {
        name: "Organization / Institution",
      })
    )
    await user.click(
      await screen.findByRole("option", { name: "Community School" })
    )
    await waitFor(() =>
      expect(requests.at(-1)?.searchParams.get("organization_id")).toBe(
        "school"
      )
    )
    expect(requests.at(-1)?.searchParams.get("assignment_type")).toBe(
      "ORGANIZATION"
    )
  })

  it("distinguishes locations with the same name by their parent path", async () => {
    navigation.pathname = "/dashboard/volunteers"
    server.use(
      http.get(`${origin}/locations/countries/:id/types`, () =>
        HttpResponse.json({
          data: [{ id: "village", name: "Village", code: "CHIWOG" }],
        })
      ),
      http.get(`${origin}/locations/search`, () =>
        HttpResponse.json({
          data: [
            {
              id: "place-a",
              country_id: "bhutan",
              location_type_id: "village",
              name: "Lungten",
              is_active: true,
            },
            {
              id: "place-b",
              country_id: "bhutan",
              location_type_id: "village",
              name: "Lungten",
              is_active: true,
            },
          ],
        })
      ),
      http.get(`${origin}/locations/:id/path`, ({ params }) =>
        HttpResponse.json({
          data: {
            country: { name: "Bhutan" },
            locations: [
              {
                id: "parent",
                name: params.id === "place-a" ? "Thimphu" : "Paro",
              },
              { id: params.id, name: "Lungten" },
            ],
          },
        })
      )
    )
    renderWithProviders(<VolunteersPage />)
    const user = userEvent.setup()
    await screen.findAllByText("Pema Dorji")
    await user.click(screen.getByRole("button", { name: "More filters" }))
    await user.click(screen.getByRole("combobox", { name: "Current location" }))
    await user.type(
      await screen.findByRole("combobox", { name: "Search locations" }),
      "Lungten"
    )
    const option = await screen.findByRole("option", { name: /Lungten.*Paro/ })
    await user.click(option)
    await waitFor(() =>
      expect(requests.at(-1)?.searchParams.get("location_id")).toBe("place-b")
    )
  })

  it("defaults the Dzongkhag coordinator country selector to Bhutan", async () => {
    navigation.pathname = "/dashboard/coordinators"
    server.use(
      http.get(`${origin}/locations/countries/bhutan/types`, () =>
        HttpResponse.json({
          data: [
            {
              id: "district",
              country_id: "bhutan",
              code: "DZONGKHAG",
              name: "Dzongkhag",
              is_active: true,
            },
          ],
        })
      )
    )
    renderWithProviders(<CoordinatorsPage />)
    const user = userEvent.setup()
    await screen.findAllByText("Pema Dorji")
    await user.click(screen.getByRole("button", { name: "Coordinator type" }))
    await user.click(
      await screen.findByRole("menuitemradio", {
        name: "Dzongkhag Coordinators",
      })
    )
    await user.click(screen.getByRole("button", { name: "More filters" }))
    await waitFor(() =>
      expect(
        screen.getByRole("combobox", { name: "Country (select Bhutan)" })
      ).toHaveTextContent("Bhutan")
    )
  })
})

describe("directory columns", () => {
  it("shows where volunteers belong and flags only accounts that are not active", async () => {
    navigation.pathname = "/dashboard/volunteers"
    permissions.push("hours.read_others")
    const volunteer = {
      username: "pema.a4b519f62c30",
      last_name: "Dorji",
      organization_name: "Community School",
      location_name: "Motithang, Thimphu",
      verified_volunteer_hours: "12.50",
      verified_coordinator_hours: "99",
    }
    server.use(
      http.get(`${origin}/coordinator/volunteers`, () =>
        HttpResponse.json({
          ...paged,
          data: [
            {
              ...volunteer,
              user_id: "one",
              first_name: "Pema",
              account_status: "ACTIVE",
            },
            {
              ...volunteer,
              user_id: "two",
              first_name: "Sonam",
              account_status: "SUSPENDED",
            },
          ],
        })
      )
    )
    renderWithProviders(<VolunteersPage />)
    const table = await screen.findByRole("table")
    const active = (await within(table).findByText("Pema Dorji")).closest("tr")!
    expect(active).toHaveTextContent("Community School")
    expect(active).toHaveTextContent("Motithang, Thimphu")
    expect(active).toHaveTextContent("12.5 h")
    expect(active).not.toHaveTextContent("Active")
    expect(
      within(table).getByText("Sonam Dorji").closest("tr")
    ).toHaveTextContent("Suspended")
    expect(table).not.toHaveTextContent("pema.a4b519f62c30")
    expect(table).not.toHaveTextContent("99 h")
    expect(
      within(table)
        .getAllByRole("columnheader")
        .map((header) => header.textContent)
    ).toEqual([
      "Volunteer",
      "Organization / Institution",
      "Location",
      "Verified hours",
      "Actions",
    ])
  })

  it("shows what each coordinator is responsible for and for how long", async () => {
    navigation.pathname = "/dashboard/coordinators"
    server.use(
      http.get(`${origin}/admin/coordinators`, ({ request }) => {
        const active =
          new URL(request.url).searchParams.get("active") === "true"
        const ended_at = active ? null : "2026-06-30T06:00:00Z"
        return HttpResponse.json({
          ...paged,
          data: [
            {
              id: "person",
              username: "pema",
              full_name: "Pema Dorji",
              account_status: "ACTIVE",
              assignments: [
                {
                  id: "new",
                  assignment_type: "ORGANIZATION",
                  target_name: "Community School",
                  started_at: "2026-01-12T06:00:00Z",
                  ended_at,
                },
                {
                  id: "old",
                  assignment_type: "ORGANIZATION",
                  target_name: "Youth Centre",
                  started_at: "2025-01-12T06:00:00Z",
                  ended_at,
                },
              ],
            },
          ],
        })
      })
    )
    renderWithProviders(<CoordinatorsPage />)
    const table = await screen.findByRole("table")
    const row = within(table).getByText("Pema Dorji").closest("tr")!
    expect(row).toHaveTextContent("Cluster Coordinator")
    expect(row).toHaveTextContent("Community School")
    expect(row).toHaveTextContent("and 1 more")
    expect(row).toHaveTextContent("12 Jan 2026")
    expect(
      within(table)
        .getAllByRole("columnheader")
        .map((header) => header.textContent)
    ).toEqual([
      "Coordinator",
      "Coordinator type",
      "Assigned to",
      "Since",
      "Actions",
    ])
    const user = userEvent.setup()
    await user.click(screen.getByRole("button", { name: /^Assignment:/ }))
    await user.click(
      await screen.findByRole("menuitemradio", { name: "Ended assignments" })
    )
    await waitFor(() =>
      expect(screen.getByRole("table")).toHaveTextContent(
        "12 Jan 2026 – 30 Jun 2026"
      )
    )
    expect(
      within(screen.getByRole("table")).getByRole("columnheader", {
        name: "Period",
      })
    ).toBeInTheDocument()
  })
})
