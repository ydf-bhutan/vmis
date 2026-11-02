import { fireEvent, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { describe, expect, it, vi } from "vitest"
import { VolunteerRegistrationForm } from "@/features/registration/components/volunteer-registration-form"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { setRegistrationOwner } from "@/features/registration/api/registration-api"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"

const origin = "https://api.vmis.test"
const country = {
  id: "00000000-0000-4000-8000-000000000001",
  iso2: "IN",
  name: "India",
  structured_locations_enabled: false,
}
const org = {
  id: "00000000-0000-4000-8000-000000000002",
  name: "Approved School",
  country_id: country.id,
  location_id: null,
  status: "ACTIVE",
}
const meta = {
  page: 1,
  page_size: 100,
  total_items: 0,
  total_pages: 1,
  has_next: false,
  has_previous: false,
}
describe("dashboard participation setup", () => {
  it("saves completed steps and resumes them without creating or signing into an account again", async () => {
    Object.defineProperty(HTMLElement.prototype, "scrollIntoView", {
      configurable: true,
      value: vi.fn(),
    })
    setAccessToken("verified-access")
    setRegistrationOwner("")
    const identity = {
      id: "verified-user",
      email: "saved@example.test",
      username: "vmis_generated",
      status: "ACTIVE",
      permissions: ["profile.read", "profile.update", "activities.read"],
    }
    let profile: Record<string, unknown> = {
      first_name: "Test",
      middle_name: null,
      last_name: null,
      phone: null,
      gender: null,
      date_of_birth: null,
      country_id: null,
      location_id: null,
      marital_status: null,
      qualification_id: null,
      address_text: null,
    }
    let membership: Record<string, unknown> | null = null
    const patches: Record<string, unknown>[] = []
    server.use(
      http.get(`${origin}/api/v1/auth/me`, () =>
        HttpResponse.json({ data: identity })
      ),
      http.get(`${origin}/api/v1/me/portfolio`, () =>
        HttpResponse.json({
          data: {
            account: identity,
            profile,
            country: profile.country_id ? country : null,
            location_path: [],
            membership,
            participation: null,
            eligibility: { email_verified: true },
          },
        })
      ),
      http.patch(
        `${origin}/api/v1/me/portfolio/personal`,
        async ({ request }) => {
          const patch = (await request.json()) as Record<string, unknown>
          patches.push(patch)
          profile = { ...profile, ...patch }
          return HttpResponse.json({ data: profile })
        }
      ),
      http.patch(`${origin}/api/v1/me/portfolio/participation`, () =>
        HttpResponse.json({ data: {} })
      ),
      http.get(`${origin}/api/v1/me/onboarding-status`, () =>
        HttpResponse.json({
          data: {
            account: { created: true, email_verified: true },
            volunteer: {
              volunteer_role: true,
              profile_complete: Boolean(profile.date_of_birth),
              organization_membership_status: membership?.status ?? null,
              consent_required: false,
              consent_status: null,
              eligible_for_participation: false,
              blocking_reasons: ["ORGANIZATION_MEMBERSHIP_NOT_ACTIVE"],
            },
            coordinator_applications: [],
          },
        })
      ),
      http.get(`${origin}/api/v1/me/volunteer-consent`, () =>
        HttpResponse.json({ detail: "No consent" }, { status: 404 })
      ),
      http.get(`${origin}/api/v1/me/organization-registration-requests`, () =>
        HttpResponse.json({ data: [], meta })
      ),
      http.get(`${origin}/api/v1/me/organization-memberships`, () =>
        HttpResponse.json({ data: membership ? [membership] : [], meta })
      ),
      http.post(
        `${origin}/api/v1/me/organization-memberships`,
        async ({ request }) => {
          expect(await request.json()).toEqual({
            organization_id: org.id,
            is_primary: true,
          })
          membership = {
            id: "membership-1",
            organization_id: org.id,
            organization_name: org.name,
            status: "PENDING",
            is_primary: true,
          }
          return HttpResponse.json({ data: membership })
        }
      ),
      http.get(`${origin}/api/v1/locations/countries`, () =>
        HttpResponse.json({ data: [country], meta })
      ),
      http.get(`${origin}/api/v1/organization-types`, () =>
        HttpResponse.json({ data: [] })
      ),
      http.get(`${origin}/api/v1/organizations`, () =>
        HttpResponse.json({ data: [org], meta })
      ),
      http.get(`${origin}/api/v1/public/qualifications`, () =>
        HttpResponse.json({ data: [], meta })
      ),
      http.get(`${origin}/api/v1/public/volunteer-terms`, () =>
        HttpResponse.json({
          data: [
            { id: "00000000-0000-4000-8000-000000000003", name: "One year" },
          ],
          meta,
        })
      ),
      http.get(`${origin}/api/v1/onboarding/options`, () =>
        HttpResponse.json({
          data: {
            consent_policy: "NONE",
            consent_age_threshold: 18,
            allow_independent_volunteers: false,
            membership_requires_verification: true,
            coordinator_documents_required: false,
            coordinator_email_verification_required: true,
          },
        })
      )
    )
    const user = userEvent.setup()
    const first = renderWithProviders(<VolunteerRegistrationForm />)
    fireEvent.change(
      await screen.findByLabelText("Date of birth", { exact: false }),
      { target: { value: "2005-10-30" } }
    )
    await user.click(screen.getByRole("combobox", { name: /Gender/ }))
    await user.click(screen.getByRole("option", { name: "Other" }))
    await user.type(
      screen.getByLabelText("Phone number", {
        exact: false,
        selector: "input",
      }),
      "17123456"
    )
    await user.click(screen.getByRole("button", { name: "Save and continue" }))
    await screen.findByRole("combobox", { name: /Country/ })
    expect(patches).toHaveLength(1)
    expect(patches[0]).toMatchObject({
      date_of_birth: "2005-10-30",
      gender: "OTHER",
      phone: "+97517123456",
    })
    expect(patches[0]).not.toHaveProperty("country_id")
    first.unmount()
    first.queryClient.clear()

    const second = renderWithProviders(<VolunteerRegistrationForm />)
    await user.click(await screen.findByRole("combobox", { name: /Country/ }))
    await user.click(await screen.findByRole("option", { name: "India" }))
    await user.click(
      screen.getByRole("combobox", { name: "Organization / Institution" })
    )
    await user.click(
      await screen.findByRole("option", { name: "Approved School" })
    )
    await user.click(screen.getByRole("button", { name: "Save and continue" }))
    await waitFor(() => expect(membership?.status).toBe("PENDING"))
    await screen.findByText("Read the", { exact: false })
    expect(patches[1]).toEqual({
      country_id: country.id,
      location_id: null,
      address_text: null,
    })
    expect(profile.date_of_birth).toBe("2005-10-30")
    second.unmount()
    second.queryClient.clear()
    const third = renderWithProviders(<VolunteerRegistrationForm />)
    await screen.findByText("Read the", { exact: false })
    expect(
      screen.queryByRole("combobox", { name: /Country/ })
    ).not.toBeInTheDocument()
    third.queryClient.clear()
  })
})
