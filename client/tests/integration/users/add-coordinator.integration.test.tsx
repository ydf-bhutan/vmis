import { act, fireEvent, screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { delay } from "msw"
import { afterEach, beforeEach, expect, it, vi } from "vitest"
import { CoordinatorsPage } from "@/features/coordinators/pages/coordinators-page"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn() }),
  usePathname: () => "/dashboard/coordinators/new",
  useParams: () => ({}),
}))
const origin = "https://api.vmis.test/api/v1"
const meta = {
  page: 1,
  page_size: 20,
  total_items: 1,
  total_pages: 1,
  has_next: false,
  has_previous: false,
}
let submitted: unknown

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
  submitted = null
  setAccessToken("synthetic-staff-access")
  server.use(
    http.get(`${origin}/auth/me`, () =>
      HttpResponse.json({
        data: {
          id: "admin",
          permissions: [
            "coordinators.assignments.read",
            "coordinators.assignments.manage",
            "users.read",
            "organizations.read",
          ],
        },
      })
    ),
    http.get(`${origin}/admin/coordinators`, () =>
      HttpResponse.json({ data: [], meta })
    ),
    http.get(`${origin}/users`, () =>
      HttpResponse.json({
        data: [
          { id: "person", full_name: "Pema Dorji", email: "pema@example.com" },
        ],
        meta,
      })
    ),
    http.get(`${origin}/admin/organizations`, () =>
      HttpResponse.json({
        data: [{ id: "school", name: "Community School" }],
        meta,
      })
    ),
    http.post(
      `${origin}/admin/organizations/school/coordinators/person/assign`,
      async ({ request }) => {
        submitted = await request.text()
        return HttpResponse.json({ data: { id: "assignment" } })
      }
    )
  )
})

afterEach(() => vi.unstubAllGlobals())

it("selects a person and organization before reviewing an assignment", async () => {
  const user = userEvent.setup()
  renderWithProviders(<CoordinatorsPage />)
  expect(
    await screen.findByRole("heading", { name: "Add Coordinator" })
  ).toBeVisible()
  expect(
    screen.getByRole("heading", { name: "Coordinator details" })
  ).toBeVisible()
  expect(screen.getByRole("heading", { name: "Assignment" })).toBeVisible()
  expect(
    screen.getByRole("button", { name: "Review Assignment" })
  ).toBeDisabled()
  const person = await screen.findByRole("combobox", { name: "Existing user" })
  await user.click(person)
  expect(
    await screen.findByLabelText("Pema Dorji\'s initials")
  ).toBeInTheDocument()
  await user.click(await screen.findByRole("option", { name: /Pema Dorji/ }))
  await user.click(
    screen.getByRole("combobox", { name: "Organization / Institution" })
  )
  const organizationOption = await screen.findByRole("option", {
    name: "Community School",
  })
  expect(
    organizationOption.querySelector('[data-slot="avatar-fallback"]')
  ).toBeInTheDocument()
  await user.click(organizationOption)
  expect(screen.queryByText("Page 1")).not.toBeInTheDocument()
  await user.click(screen.getByRole("button", { name: "Review Assignment" }))
  const dialog = screen.getByRole("alertdialog")
  expect(within(dialog).getByText(/Pema Dorji.*Community School/)).toBeVisible()
  await user.click(
    within(dialog).getByRole("button", { name: "Assign Coordinator" })
  )
  expect(submitted).toBe("")
})

it("loads more users on scroll and keeps previous results selectable", async () => {
  let requestedPage = ""
  server.use(
    http.get(`${origin}/users`, ({ request }) => {
      requestedPage = new URL(request.url).searchParams.get("page") ?? ""
      const page = Number(requestedPage)
      return HttpResponse.json({
        data:
          page === 1
            ? [
                {
                  id: "person",
                  full_name: "Pema Dorji",
                  email: "pema@example.com",
                },
              ]
            : [
                {
                  id: "person-2",
                  full_name: "Sonam",
                  email: "sonam@example.com",
                },
              ],
        meta: {
          ...meta,
          page,
          total_items: 21,
          total_pages: 2,
          has_next: page === 1,
        },
      })
    })
  )
  const user = userEvent.setup()
  renderWithProviders(<CoordinatorsPage />)
  await user.click(
    await screen.findByRole("combobox", { name: "Existing user" })
  )
  expect(
    await screen.findByRole("option", { name: /Pema Dorji/ })
  ).toBeVisible()
  fireEvent.scroll(screen.getByRole("listbox"))
  expect(await screen.findByRole("option", { name: /Sonam/ })).toBeVisible()
  expect(screen.getByRole("option", { name: /Pema Dorji/ })).toBeVisible()
  expect(requestedPage).toBe("2")
  await user.click(screen.getByRole("option", { name: /Pema Dorji/ }))
  expect(
    screen.getByRole("combobox", { name: "Existing user" })
  ).toHaveTextContent("Pema Dorji")
})

it("loads more Organizations / Institutions on scroll", async () => {
  let requestedPage = ""
  server.use(
    http.get(`${origin}/admin/organizations`, ({ request }) => {
      requestedPage = new URL(request.url).searchParams.get("page") ?? ""
      const page = Number(requestedPage)
      return HttpResponse.json({
        data:
          page === 1
            ? [{ id: "school", name: "Community School" }]
            : [{ id: "college", name: "Community College" }],
        meta: {
          ...meta,
          page,
          total_items: 21,
          total_pages: 2,
          has_next: page === 1,
        },
      })
    })
  )
  const user = userEvent.setup()
  renderWithProviders(<CoordinatorsPage />)
  await user.click(
    await screen.findByRole("combobox", { name: "Organization / Institution" })
  )
  expect(
    await screen.findByRole("option", { name: "Community School" })
  ).toBeVisible()
  fireEvent.scroll(screen.getByRole("listbox"))
  expect(
    await screen.findByRole("option", { name: "Community College" })
  ).toBeVisible()
  expect(screen.getByRole("option", { name: "Community School" })).toBeVisible()
  expect(requestedPage).toBe("2")
})

it("searches users and Organizations / Institutions inside each dropdown", async () => {
  let userSearch = ""
  let organizationSearch = ""
  server.use(
    http.get(`${origin}/users`, ({ request }) => {
      userSearch = new URL(request.url).searchParams.get("search") ?? ""
      return HttpResponse.json({
        data:
          userSearch === "purna"
            ? [
                {
                  id: "person",
                  full_name: "Purna Bdr",
                  email: "purna@example.com",
                },
              ]
            : [],
        meta,
      })
    }),
    http.get(`${origin}/admin/organizations`, ({ request }) => {
      organizationSearch = new URL(request.url).searchParams.get("search") ?? ""
      return HttpResponse.json({
        data:
          organizationSearch === "college"
            ? [{ id: "school", name: "Community College" }]
            : [],
        meta,
      })
    })
  )
  const user = userEvent.setup()
  renderWithProviders(<CoordinatorsPage />)
  await screen.findByRole("heading", { name: "Add Coordinator" })
  await user.click(
    await screen.findByRole("combobox", { name: "Existing user" })
  )
  await user.type(
    await screen.findByRole("combobox", { name: "Search existing users" }),
    "purna"
  )
  expect(await screen.findByRole("option", { name: /Purna Bdr/ })).toBeVisible()
  expect(userSearch).toBe("purna")
  await user.click(screen.getByRole("option", { name: /Purna Bdr/ }))
  await user.click(
    screen.getByRole("combobox", { name: "Organization / Institution" })
  )
  await user.type(
    await screen.findByRole("combobox", {
      name: "Search Organizations / Institutions",
    }),
    "college"
  )
  expect(
    await screen.findByRole("option", { name: /Community College/ })
  ).toBeVisible()
  expect(organizationSearch).toBe("college")
})

it("requests an avatar through the managed-user endpoint", async () => {
  let avatarRequested = false
  server.use(
    http.get(`${origin}/users`, () =>
      HttpResponse.json({
        data: [
          {
            id: "person",
            full_name: "Pema Dorji",
            email: "pema@example.com",
            avatar_file_id: "photo",
          },
        ],
        meta,
      })
    ),
    http.get(`${origin}/users/person/avatar-url`, () => {
      avatarRequested = true
      return HttpResponse.json({
        data: {
          file_id: "photo",
          download_url: "https://storage.example.test/photo.png",
          expires_at: new Date(Date.now() + 600000).toISOString(),
        },
      })
    })
  )
  const user = userEvent.setup()
  renderWithProviders(<CoordinatorsPage />)
  await user.click(
    await screen.findByRole("combobox", { name: "Existing user" })
  )
  expect(
    await screen.findByRole("option", { name: /Pema Dorji/ })
  ).toBeVisible()
  await waitFor(() => expect(avatarRequested).toBe(true))
})

it("loads an Organization / Institution logo through its authorized endpoint", async () => {
  let logoRequested = false
  server.use(
    http.get(`${origin}/admin/organizations`, () =>
      HttpResponse.json({
        data: [
          { id: "school", name: "Community School", logo_file_id: "logo" },
        ],
        meta,
      })
    ),
    http.get(`${origin}/organizations/school/logo-url`, () => {
      logoRequested = true
      return HttpResponse.json({
        data: {
          download_url: "https://storage.example.test/logo.png",
          expires_at: new Date(Date.now() + 600000).toISOString(),
        },
      })
    })
  )
  const user = userEvent.setup()
  renderWithProviders(<CoordinatorsPage />)
  await user.click(
    await screen.findByRole("combobox", { name: "Organization / Institution" })
  )
  expect(
    await screen.findByRole("option", { name: "Community School" })
  ).toBeVisible()
  await waitFor(() => expect(logoRequested).toBe(true))
})

it("keeps loaded users and offers retry when loading the next page fails", async () => {
  let failSecondPage = true
  server.use(
    http.get(`${origin}/users`, ({ request }) => {
      const page = Number(new URL(request.url).searchParams.get("page") || "1")
      if (page === 2 && failSecondPage)
        return HttpResponse.json(
          { detail: "Temporarily unavailable" },
          { status: 403 }
        )
      return HttpResponse.json({
        data:
          page === 1
            ? [
                {
                  id: "person",
                  full_name: "Pema Dorji",
                  email: "pema@example.com",
                },
              ]
            : [
                {
                  id: "person-2",
                  full_name: "Sonam",
                  email: "sonam@example.com",
                },
              ],
        meta: {
          ...meta,
          page,
          total_items: 21,
          total_pages: 2,
          has_next: page === 1,
        },
      })
    })
  )
  const user = userEvent.setup()
  renderWithProviders(<CoordinatorsPage />)
  await user.click(
    await screen.findByRole("combobox", { name: "Existing user" })
  )
  expect(
    await screen.findByRole("option", { name: /Pema Dorji/ })
  ).toBeVisible()
  fireEvent.scroll(screen.getByRole("listbox"))
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "Could not load more results"
  )
  expect(screen.getByRole("option", { name: /Pema Dorji/ })).toBeVisible()
  failSecondPage = false
  await user.click(
    screen.getByRole("button", { name: "Retry loading results" })
  )
  expect(await screen.findByRole("option", { name: /Sonam/ })).toBeVisible()
})

it("restarts at the first page for a new search and ignores older results", async () => {
  let pageTwoStarted = false
  server.use(
    http.get(`${origin}/users`, async ({ request }) => {
      const url = new URL(request.url)
      const page = Number(url.searchParams.get("page") || "1")
      const term = url.searchParams.get("search") || ""
      if (!term && page === 2) {
        pageTwoStarted = true
        await delay(300)
        return HttpResponse.json({
          data: [
            {
              id: "old-page",
              full_name: "Old result",
              email: "old@example.com",
            },
          ],
          meta: { ...meta, page, has_next: false },
        })
      }
      return HttpResponse.json({
        data: term
          ? [
              {
                id: "new-result",
                full_name: "New result",
                email: "new@example.com",
              },
            ]
          : [
              {
                id: "person",
                full_name: "Pema Dorji",
                email: "pema@example.com",
              },
            ],
        meta: {
          ...meta,
          page,
          total_items: term ? 1 : 21,
          total_pages: term ? 1 : 2,
          has_next: !term,
        },
      })
    })
  )
  const user = userEvent.setup()
  renderWithProviders(<CoordinatorsPage />)
  await user.click(
    await screen.findByRole("combobox", { name: "Existing user" })
  )
  expect(
    await screen.findByRole("option", { name: /Pema Dorji/ })
  ).toBeVisible()
  fireEvent.scroll(screen.getByRole("listbox"))
  await waitFor(() => expect(pageTwoStarted).toBe(true))
  await user.type(
    screen.getByRole("combobox", { name: "Search existing users" }),
    "new"
  )
  expect(
    await screen.findByRole("option", { name: /New result/ })
  ).toBeVisible()
  await delay(350)
  expect(
    screen.queryByRole("option", { name: /Old result/ })
  ).not.toBeInTheDocument()
  expect(
    screen.queryByRole("option", { name: /Pema Dorji/ })
  ).not.toBeInTheDocument()
})

it("automatically loads another page when the scroll sentinel is visible", async () => {
  let triggerIntersection: (() => void) | undefined
  const observed = vi.fn()
  vi.stubGlobal(
    "IntersectionObserver",
    class {
      constructor(callback: IntersectionObserverCallback) {
        triggerIntersection = () =>
          callback(
            [{ isIntersecting: true } as IntersectionObserverEntry],
            this as unknown as IntersectionObserver
          )
      }
      observe = observed
      disconnect() {}
      unobserve() {}
    }
  )
  server.use(
    http.get(`${origin}/users`, ({ request }) => {
      const page = Number(new URL(request.url).searchParams.get("page") || "1")
      return HttpResponse.json({
        data:
          page === 1
            ? [
                {
                  id: "person",
                  full_name: "Pema Dorji",
                  email: "pema@example.com",
                },
              ]
            : [
                {
                  id: "person-2",
                  full_name: "Sonam",
                  email: "sonam@example.com",
                },
              ],
        meta: {
          ...meta,
          page,
          total_items: 21,
          total_pages: 2,
          has_next: page === 1,
        },
      })
    })
  )
  const user = userEvent.setup()
  renderWithProviders(<CoordinatorsPage />)
  await user.click(
    await screen.findByRole("combobox", { name: "Existing user" })
  )
  expect(
    await screen.findByRole("option", { name: /Pema Dorji/ })
  ).toBeVisible()
  await waitFor(() => expect(observed).toHaveBeenCalled())
  act(() => triggerIntersection?.())
  expect(await screen.findByRole("option", { name: /Sonam/ })).toBeVisible()
})
