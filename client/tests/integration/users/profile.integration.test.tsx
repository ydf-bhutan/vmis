import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { ProfilePage } from "@/features/portfolios/pages/profile-page"
import { AccountSettingsPage } from "@/features/account/pages/account-settings-page"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { renderWithProviders } from "@/tests/render"
import { locationHandlers } from "@/tests/mocks/locations"
import { server } from "@/tests/mocks/server"

const navigation = vi.hoisted(() => ({
  pathname: "/dashboard/profile",
  push: vi.fn(),
  replace: vi.fn(),
}))
vi.mock("next/navigation", () => ({
  useRouter: () => navigation,
  usePathname: () => navigation.pathname,
}))
const origin = "https://api.vmis.test"
const myCertificatesPath = `${origin}/api/v1/events/certificates/me`
const emptyCertificatePage = {
  data: [],
  meta: { page: 1, page_size: 8, total_items: 0 },
}
const identity = {
  id: "profile-owner",
  email: "profile@example.test",
  username: "profile_owner",
  first_name: "Pema",
  last_name: "Dorji",
  full_name: "Pema Dorji",
  status: "ACTIVE",
  permissions: ["profile.read", "profile.update"],
}
const roles = [{ id: "volunteer", code: "VOLUNTEER", name: "Volunteer" }]
const profile = {
  first_name: "Pema",
  last_name: "Dorji",
  cid: null,
  cid_status: "NO_CID",
  date_of_birth: null,
  gender: null,
  phone: null,
  marital_status: null,
  bio: "Support my community",
  location_id: null,
}
const portfolio = {
  account: identity,
  roles,
  profile,
  participation: {
    qualification: "Degree",
    qualification_id: "qualification-1",
    skills: ["Teamwork"],
    education_details: null,
  },
  location_path: [],
  membership: null,
  eligibility: {
    email_verified: true,
    volunteer_role: true,
    consent_required: false,
    consent_status: null,
    organization_membership_status: null,
    eligible_for_participation: false,
    blocking_reasons: [],
  },
  organization_assignments: [],
  administrative_area_assignments: [],
}
beforeEach(() => {
  navigation.pathname = "/dashboard/profile"
  navigation.push.mockClear()
  navigation.replace.mockClear()
  setAccessToken("synthetic-profile-access")
  server.use(
    http.get(`${origin}/api/v1/auth/me`, () =>
      HttpResponse.json({ data: identity })
    ),
    http.get(`${origin}/api/v1/me/portfolio`, () =>
      HttpResponse.json({ data: portfolio })
    ),
    http.get(myCertificatesPath, () => HttpResponse.json(emptyCertificatePage)),
    http.get(`${origin}/api/v1/me/account`, () =>
      HttpResponse.json({
        data: {
          account: identity,
          roles,
          email_verified_at: "2026-01-01T00:00:00Z",
          last_login_at: null,
          password_changed_at: null,
          created_at: "2026-01-01T00:00:00Z",
        },
      })
    ),
    ...locationHandlers
  )
})

describe("combined owner profile and separate settings", () => {
  it("shows event and badge certificates together and previews an owned PDF", async () => {
    const details = {
      title: "Certificate of Volunteerism",
      issued_at: "2026-12-18T00:00:00Z",
    }
    server.use(
      http.get(myCertificatesPath, () =>
        HttpResponse.json({
          data: [
            {
              ...details,
              id: "event-certificate",
              certificate_code: "YVIA-EVENT",
              kind: "EVENT",
              event_title: "Community Cleanup",
            },
            {
              ...details,
              id: "badge-certificate",
              certificate_code: "YVIA-BADGE",
              kind: "BADGE",
              badge_name: "Community Builder",
            },
          ],
          meta: { ...emptyCertificatePage.meta, total_items: 2 },
        })
      ),
      http.get(`${myCertificatesPath}/badge-certificate/pdf`, ({ request }) => {
        expect(request.headers.get("Authorization")).toBe(
          "Bearer synthetic-profile-access"
        )
        return new HttpResponse("%PDF-1.7", {
          headers: { "Content-Type": "application/pdf" },
        })
      })
    )
    const revoke = vi.fn()
    vi.stubGlobal(
      "URL",
      class extends URL {
        static createObjectURL = () => "blob:certificate-preview"
        static revokeObjectURL = revoke
      }
    )
    try {
      const user = userEvent.setup()
      renderWithProviders(<ProfilePage />)
      expect(
        await screen.findByRole("heading", { name: "My certificates" })
      ).toBeVisible()
      expect(await screen.findByText("Community Cleanup")).toBeVisible()
      expect(screen.getByText("Community Builder")).toBeVisible()
      await user.click(
        screen.getByRole("button", {
          name: "View certificate for Community Builder",
        })
      )
      expect(
        await screen.findByRole("link", { name: "Download PDF" })
      ).toHaveAttribute("download", "Certificate-YVIA-BADGE.pdf")
      await user.keyboard("{Escape}")
      expect(revoke).toHaveBeenCalledWith("blob:certificate-preview")
    } finally {
      vi.unstubAllGlobals()
    }
  })

  it("combines membership and coordinator appointment and links to applications", async () => {
    server.use(
      http.get(`${origin}/api/v1/me/portfolio`, () =>
        HttpResponse.json({
          data: {
            ...portfolio,
            roles: [
              ...roles,
              {
                id: "coordinator",
                code: "CLUSTER_COORDINATOR",
                name: "Cluster Coordinator",
              },
            ],
            membership: {
              organization_id: "school",
              organization_name: "Community school",
              status: "ACTIVE",
            },
            organization_assignments: [
              {
                id: "assignment",
                organization_id: "school",
                scope_name: "Community school",
                is_current: true,
                is_active: true,
                started_at: "2026-01-01T00:00:00Z",
                ended_at: null,
              },
            ],
          },
        })
      )
    )
    renderWithProviders(<ProfilePage />)
    const heading = await screen.findByRole("heading", {
      name: "Organizations / Institutions",
    })
    const card = heading.closest('[data-slot="card"]')!
    expect(
      within(card as HTMLElement).getAllByText("Community school")
    ).toHaveLength(1)
    expect(within(card as HTMLElement).getByText("Member")).toBeVisible()
    expect(within(card as HTMLElement).getByText("Coordinator")).toBeVisible()
    expect(
      within(card as HTMLElement).getByRole("link", {
        name: "View coordinator applications",
      })
    ).toHaveAttribute("href", "/dashboard/my-coordinator-applications")
    expect(
      screen.getByRole("heading", { name: "Guardian consent" })
    ).toBeVisible()
  })
  it("selects a calling code, validates its number and retains edits after a failed save", async () => {
    let saved: Record<string, unknown> | undefined
    let attempts = 0
    server.use(
      http.patch(
        `${origin}/api/v1/me/portfolio/personal`,
        async ({ request }) => {
          saved = (await request.json()) as Record<string, unknown>
          attempts += 1
          return attempts === 1
            ? HttpResponse.json({ detail: "Save unavailable" }, { status: 503 })
            : HttpResponse.json({ data: { ...profile, ...saved } })
        }
      )
    )
    const user = userEvent.setup()
    renderWithProviders(<ProfilePage view="personal" />)
    const phone = await screen.findByLabelText("Contact number", {
      selector: "input",
    })
    await user.click(
      screen.getByRole("combobox", { name: /Contact number country code/ })
    )
    await user.type(
      await screen.findByLabelText("Contact number country search"),
      "India"
    )
    await user.click(await screen.findByRole("option", { name: /^India\b/ }))
    await user.type(phone, "123")
    await user.click(screen.getByRole("button", { name: "Save changes" }))
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "valid phone number for India (+91)"
    )
    expect(attempts).toBe(0)
    await user.clear(phone)
    await user.type(phone, "9876543210")
    await user.click(screen.getByRole("button", { name: "Save changes" }))
    expect(await screen.findByText("Save unavailable")).toBeVisible()
    expect(phone).toHaveValue("9876543210")
    expect(saved).toEqual({ phone: "+919876543210" })
    await user.click(screen.getByRole("button", { name: "Save changes" }))
    await waitFor(() =>
      expect(navigation.push).toHaveBeenCalledWith("/dashboard/profile")
    )
    expect(attempts).toBe(2)
  })
  it("shows the saved address and lets a smaller area be cleared", async () => {
    const types = [
      { id: "dzongkhag", code: "DZONGKHAG", name: "Dzongkhag" },
      { id: "gewog", code: "GEWOG", name: "Gewog" },
      { id: "chiwog", code: "CHIWOG", name: "Chiwog" },
    ]
    const locations = [
      {
        id: "tsirang",
        name: "Tsirang",
        location_type_id: "dzongkhag",
        parent_id: null,
      },
      {
        id: "tsholingkhar",
        name: "Tsholingkhar",
        location_type_id: "gewog",
        parent_id: "tsirang",
      },
      {
        id: "droobchhug",
        name: "Droobchhug",
        location_type_id: "chiwog",
        parent_id: "tsholingkhar",
      },
    ]
    let saved: unknown
    server.use(
      http.get(`${origin}/api/v1/me/portfolio`, () =>
        HttpResponse.json({
          data: {
            ...portfolio,
            location_path: locations,
            profile: {
              ...profile,
              location_id: "droobchhug",
            },
          },
        })
      ),
      http.get(`${origin}/api/v1/locations/hierarchy`, () =>
        HttpResponse.json({ data: { types, parent_rules: [] } })
      ),
      http.get(`${origin}/api/v1/locations/:id/path`, () =>
        HttpResponse.json({ data: { locations } })
      ),
      http.get(`${origin}/api/v1/locations/roots`, () =>
        HttpResponse.json({ data: [locations[0]], meta: { total_pages: 1 } })
      ),
      http.get(`${origin}/api/v1/locations/:id/children`, ({ params }) =>
        HttpResponse.json({
          data: locations.filter((row) => row.parent_id === params.id),
          meta: { total_pages: 1 },
        })
      ),
      http.patch(
        `${origin}/api/v1/me/portfolio/personal`,
        async ({ request }) => {
          saved = await request.json()
          return HttpResponse.json({ data: profile })
        }
      )
    )
    const user = userEvent.setup()
    renderWithProviders(<ProfilePage view="personal" />)
    expect(
      await screen.findByRole("heading", { name: "Current address" })
    ).toBeVisible()
    expect(
      await screen.findByText("Tsirang / Tsholingkhar / Droobchhug")
    ).toBeVisible()
    expect(
      screen.queryByRole("textbox", { name: /address/i })
    ).not.toBeInTheDocument()
    await user.click(await screen.findByRole("combobox", { name: "Chiwog" }))
    await user.click(
      await screen.findByRole("option", { name: "Clear selection" })
    )
    await user.click(screen.getByRole("button", { name: "Save changes" }))
    await waitFor(() => expect(saved).toEqual({ location_id: "tsholingkhar" }))
  })
  it("asks for a CID and accepts people without one", async () => {
    const saved: unknown[] = []
    server.use(
      http.get(`${origin}/api/v1/me/portfolio`, () =>
        HttpResponse.json({
          data: {
            ...portfolio,
            profile: {
              ...profile,
              date_of_birth: "2000-01-01",
              gender: "FEMALE",
              phone: "+97517123456",
              cid_status: null,
            },
          },
        })
      ),
      http.patch(
        `${origin}/api/v1/me/portfolio/personal`,
        async ({ request }) => {
          saved.push(await request.json())
          return HttpResponse.json({ data: profile })
        }
      )
    )
    const user = userEvent.setup()
    renderWithProviders(<ProfilePage view="personal" />)
    const choice = await screen.findByRole("combobox", { name: /^CID/ })
    expect(screen.queryByText(/nationality|country of/i)).toBeNull()
    const phone = screen.getByLabelText(/Contact number/, { selector: "input" })
    await user.clear(phone)
    await user.type(phone, "17654321")
    await user.click(screen.getByRole("button", { name: "Save changes" }))
    expect(
      await screen.findByText("Select whether you have a CID.")
    ).toBeVisible()
    await user.click(choice)
    await user.click(
      await screen.findByRole("option", { name: "I have a CID" })
    )
    await user.type(screen.getByLabelText(/CID number/), "123")
    await user.click(screen.getByRole("button", { name: "Save changes" }))
    expect(
      await screen.findByText("Enter an 11-digit CID number.")
    ).toBeVisible()
    expect(saved).toEqual([])
    await user.click(choice)
    await user.click(
      await screen.findByRole("option", { name: "I don't have a CID" })
    )
    expect(screen.queryByLabelText(/CID number/)).not.toBeInTheDocument()
    await user.click(screen.getByRole("button", { name: "Save changes" }))
    await waitFor(() =>
      expect(saved).toEqual([{ cid_status: "NO_CID", phone: "+97517654321" }])
    )
  })
  it("renders the hierarchy as one current address on the overview", async () => {
    server.use(
      http.get(`${origin}/api/v1/me/portfolio`, () =>
        HttpResponse.json({
          data: {
            ...portfolio,
            location_path: [{ name: "Tsirang" }, { name: "Tsholingkhar" }],
          },
        })
      )
    )
    renderWithProviders(<ProfilePage />)
    const address = await screen.findByText("Current address")
    expect(
      within(address.parentElement!).getByText("Tsirang / Tsholingkhar")
    ).toBeVisible()
  })
  it("preserves access to previous coordinator appointment records", async () => {
    server.use(
      http.get(`${origin}/api/v1/me/portfolio`, () =>
        HttpResponse.json({
          data: {
            ...portfolio,
            roles: [
              {
                id: "coordinator",
                code: "CLUSTER_COORDINATOR",
                name: "Cluster coordinator",
              },
            ],
            organization_assignments: [
              {
                id: "previous-appointment",
                scope_name: "Former school",
                is_current: false,
                is_active: false,
                started_at: "2025-01-01T00:00:00Z",
                ended_at: "2026-01-01T00:00:00Z",
              },
            ],
          },
        })
      )
    )
    const user = userEvent.setup()
    renderWithProviders(<ProfilePage />)
    const history = await screen.findByRole("button", {
      name: "View appointment history",
    })
    expect(screen.queryByText("Former school")).not.toBeInTheDocument()
    await user.click(history)
    expect(screen.getByText("Former school")).toBeVisible()
    expect(history).toHaveAttribute("aria-expanded", "true")
  })
  it("does not impose participation setup on an administrator account", async () => {
    server.use(
      http.get(`${origin}/api/v1/me/portfolio`, () =>
        HttpResponse.json({
          data: {
            ...portfolio,
            roles: [{ id: "admin", code: "ADMIN", name: "Administrator" }],
            participation: null,
            eligibility: { ...portfolio.eligibility, volunteer_role: false },
          },
        })
      )
    )
    renderWithProviders(<ProfilePage />)
    expect(
      await screen.findByRole("heading", { name: "Pema Dorji" })
    ).toBeVisible()
    expect(
      screen.queryByRole("heading", { name: "Complete your profile" })
    ).not.toBeInTheDocument()
    expect(
      screen.queryByRole("heading", { name: "Participation" })
    ).not.toBeInTheDocument()
  })
  it("shows identity, programme details and an actionable completion prompt together", async () => {
    renderWithProviders(<ProfilePage application="cluster" />)
    expect(
      await screen.findByRole("heading", { name: "Pema Dorji" })
    ).toBeVisible()
    expect(screen.getByText("Support my community")).toBeVisible()
    expect(screen.getByText("Degree")).toBeVisible()
    expect(
      screen.getByRole("heading", { name: "Complete your profile" })
    ).toBeVisible()
    expect(
      screen.getByRole("link", { name: "Complete details" })
    ).toHaveAttribute("href", "/dashboard/profile/edit?application=cluster")
    expect(
      screen.getByRole("link", { name: "Edit experience & education" })
    ).toHaveAttribute(
      "href",
      "/dashboard/profile/programme?application=cluster"
    )
    expect(
      screen.queryByRole("tab", { name: "Volunteer registration" })
    ).not.toBeInTheDocument()
  })
  it("returns a volunteer to their chosen coordinator application after saving personal details", async () => {
    server.use(
      http.get(`${origin}/api/v1/me/portfolio`, () =>
        HttpResponse.json({
          data: {
            ...portfolio,
            profile: {
              ...profile,
              date_of_birth: "2000-01-01",
              gender: "OTHER",
              cid_status: null,
            },
          },
        })
      ),
      http.patch(
        `${origin}/api/v1/me/portfolio/personal`,
        async ({ request }) => {
          expect(await request.json()).toEqual({ phone: "+97517123456" })
          return HttpResponse.json({ data: {} })
        }
      )
    )
    const user = userEvent.setup()
    renderWithProviders(<ProfilePage view="personal" application="cluster" />)
    await user.type(
      await screen.findByLabelText(/Contact number/, { selector: "input" }),
      "17123456"
    )
    expect(screen.queryByText("Guardian consent")).not.toBeInTheDocument()
    await user.click(screen.getByRole("button", { name: "Save and continue" }))
    await waitFor(() =>
      expect(navigation.push).toHaveBeenCalledWith(
        "/dashboard/my-coordinator-applications/cluster"
      )
    )
  })
  it("edits programme information without an interests field or payload", async () => {
    let saved: Record<string, unknown> | undefined
    server.use(
      http.patch(
        `${origin}/api/v1/me/portfolio/participation`,
        async ({ request }) => {
          saved = (await request.json()) as Record<string, unknown>
          return HttpResponse.json({ data: {} })
        }
      )
    )
    const user = userEvent.setup()
    renderWithProviders(<ProfilePage view="programme" />)
    expect(
      await screen.findByLabelText("Education and experience")
    ).toBeVisible()
    expect(screen.queryByLabelText("Interests")).not.toBeInTheDocument()
    await user.type(
      screen.getByLabelText("Education and experience"),
      " Updated"
    )
    await user.click(screen.getByRole("button", { name: "Save changes" }))
    await waitFor(() => expect(saved).toBeDefined())
    expect(saved).not.toHaveProperty("interests")
  })
  it("saves names without sending username, programme fields or another user ID", async () => {
    let saved: Record<string, unknown> | undefined
    server.use(
      http.patch(`${origin}/api/v1/me/account`, async ({ request }) => {
        saved = (await request.json()) as Record<string, unknown>
        return HttpResponse.json({ data: {} })
      })
    )
    const user = userEvent.setup()
    renderWithProviders(<ProfilePage view="identity" application="dzongkhag" />)
    const firstName = await screen.findByLabelText(/First name/)
    await user.clear(firstName)
    await user.type(firstName, "Updated")
    expect(screen.queryByLabelText(/Username/)).not.toBeInTheDocument()
    await user.click(screen.getByRole("button", { name: "Save changes" }))
    await waitFor(() =>
      expect(saved).toEqual({
        first_name: "Updated",
        last_name: "Dorji",
      })
    )
    await waitFor(() =>
      expect(navigation.push).toHaveBeenCalledWith(
        "/dashboard/profile/edit?application=dzongkhag"
      )
    )
  })
  it("keeps programme fields and personal editing out of account settings", async () => {
    navigation.pathname = "/dashboard/settings"
    renderWithProviders(<AccountSettingsPage />)
    expect(await screen.findByText("profile_owner")).toBeVisible()
    expect(screen.queryByText("Support my community")).not.toBeInTheDocument()
    expect(
      screen.queryByRole("heading", { name: "Personal details" })
    ).not.toBeInTheDocument()
    expect(screen.getByRole("link", { name: "My profile" })).toHaveAttribute(
      "href",
      "/dashboard/profile"
    )
    expect(screen.getByRole("tab", { name: "Security" })).toBeVisible()
  })
  it("updates only username from the sign-in settings editor", async () => {
    navigation.pathname = "/dashboard/settings/edit"
    let saved: Record<string, unknown> | undefined
    server.use(
      http.post(
        `${origin}/api/v1/me/account/username-availability`,
        async ({ request }) => {
          const { username } = (await request.json()) as { username: string }
          return HttpResponse.json({ data: { username, available: true } })
        }
      ),
      http.patch(`${origin}/api/v1/me/account`, async ({ request }) => {
        saved = (await request.json()) as Record<string, unknown>
        return HttpResponse.json({ data: {} })
      })
    )
    const user = userEvent.setup()
    renderWithProviders(<AccountSettingsPage />)
    const username = await screen.findByLabelText(/Username/)
    await user.clear(username)
    await user.type(username, "updated_username")
    await screen.findByText("This username is available.")
    expect(screen.queryByLabelText(/First name/)).not.toBeInTheDocument()
    await user.click(screen.getByRole("button", { name: "Save changes" }))
    await waitFor(() => expect(saved).toEqual({ username: "updated_username" }))
  })
})
