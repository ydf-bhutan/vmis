import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { OrganizationDetails } from "@/features/organizations/pages/organizations-page"
import { ManagedOrganizationPage } from "@/features/organization-memberships/pages/managed-organization-page"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"

const navigation = vi.hoisted(() => ({ push: vi.fn() }))
vi.mock("next/navigation", () => ({
  useRouter: () => navigation,
  usePathname: () => "/dashboard/organizations/org",
}))
const origin = "https://api.vmis.test/api/v1"
let permissions: string[]
let attempts: number
let fail: boolean
const paged = {
  data: [],
  meta: {
    has_next: false,
    total_items: 0,
    total_pages: 1,
    page: 1,
    page_size: 100,
  },
}
const organization = {
  id: "org",
  name: "Community School",
  organization_type_id: "school",
  status: "ACTIVE",
  country_id: null,
  location_id: null,
  logo_file_id: null,
  email: null,
  phone: null,
  registration_status: "NOT_REGISTERED",
  approved_by_user_id: null,
  approved_at: null,
  created_at: "2026-11-01T00:00:00Z",
  updated_at: "2026-11-01T00:00:00Z",
}
beforeEach(() => {
  navigation.push.mockClear()
  setAccessToken("synthetic-access")
  permissions = ["organizations.read", "organizations.delete"]
  attempts = 0
  fail = false
  server.use(
    http.get(`${origin}/auth/me`, () =>
      HttpResponse.json({ data: { id: "admin", permissions } })
    ),
    http.get(`${origin}/admin/organizations/:id`, () =>
      HttpResponse.json({ data: organization })
    ),
    http.delete(`${origin}/admin/organizations/:id`, () => {
      attempts++
      return fail
        ? HttpResponse.json(
            {
              detail:
                "Cannot delete this Organization / Institution because it has related records.",
            },
            { status: 409 }
          )
        : HttpResponse.json({ data: null })
    }),
    http.get(`${origin}/locations/countries`, () => HttpResponse.json(paged)),
    http.get(`${origin}/organization-types`, () =>
      HttpResponse.json({ data: [{ id: "school", name: "School" }] })
    ),
    http.get(`${origin}/onboarding/options`, () =>
      HttpResponse.json({ data: {} })
    ),
    http.get(`${origin}/public/qualifications`, () => HttpResponse.json(paged))
  )
})

async function openDelete() {
  const user = userEvent.setup()
  await user.click(await screen.findByRole("button", { name: /Other actions/ }))
  await user.click(await screen.findByRole("menuitem", { name: "Delete" }))
  return user
}

describe("Organization deletion", () => {
  it("opens the organization-filtered volunteer list from Manage members", async () => {
    permissions = ["organizations.read_scoped", "volunteers.read_scoped"]
    renderWithProviders(
      <OrganizationDetails id="org" onClose={vi.fn()} onEdit={vi.fn()} />
    )
    expect(
      await screen.findByRole("link", { name: "Manage members" })
    ).toHaveAttribute(
      "href",
      "/dashboard/volunteers?organization_id=org&organization_name=Community%20School"
    )
  })
  it("keeps coordinator detail and edit navigation under My Organizations / Institutions", async () => {
    permissions = ["organizations.read_scoped", "organizations.update_scoped"]
    renderWithProviders(<ManagedOrganizationPage id="org" />)
    const user = userEvent.setup()
    await user.click(await screen.findByRole("button", { name: "Edit" }))
    expect(navigation.push).toHaveBeenCalledWith(
      "/dashboard/my-organizations/manage/org/edit"
    )
    await user.click(screen.getByRole("button", { name: "Back" }))
    expect(navigation.push).toHaveBeenCalledWith("/dashboard/my-organizations")
  })
  it("requires confirmation and closes the detail after a successful deletion", async () => {
    const close = vi.fn()
    const { queryClient } = renderWithProviders(
      <OrganizationDetails id="org" onClose={close} onEdit={vi.fn()} />
    )
    const counts = ["management", "organizations", "status-counts"]
    queryClient.setQueryDefaults(counts, { gcTime: Infinity })
    queryClient.setQueryData(counts, { ACTIVE: 1 })
    const user = await openDelete()
    expect(attempts).toBe(0)
    const dialog = screen.getByRole("alertdialog")
    expect(within(dialog).getByText(/cannot be undone/i)).toBeVisible()
    await user.click(within(dialog).getByRole("button", { name: "Delete" }))
    await waitFor(() => expect(close).toHaveBeenCalledOnce())
    expect(attempts).toBe(1)
    // The list and its number cards load again.
    expect(queryClient.getQueryState(counts)?.isInvalidated).toBe(true)
  })
  it("keeps the dialog open when related records prevent deletion", async () => {
    fail = true
    const close = vi.fn()
    renderWithProviders(
      <OrganizationDetails id="org" onClose={close} onEdit={vi.fn()} />
    )
    const user = await openDelete()
    await user.click(
      within(screen.getByRole("alertdialog")).getByRole("button", {
        name: "Delete",
      })
    )
    expect(
      await within(screen.getByRole("alertdialog")).findByText(
        /has related records/
      )
    ).toBeVisible()
    expect(close).not.toHaveBeenCalled()
    await user.click(
      within(screen.getByRole("alertdialog")).getByRole("button", {
        name: "Cancel",
      })
    )
    expect(
      screen.getByRole("heading", { name: "Community School" })
    ).toBeVisible()
  })
  it("does not offer deletion without its dedicated permission", async () => {
    permissions = ["organizations.read", "organizations.archive"]
    renderWithProviders(
      <OrganizationDetails id="org" onClose={vi.fn()} onEdit={vi.fn()} />
    )
    expect(
      await screen.findByRole("heading", { name: "Community School" })
    ).toBeVisible()
    expect(
      screen.queryByRole("button", { name: /Other actions/ })
    ).not.toBeInTheDocument()
    expect(attempts).toBe(0)
  })
})
