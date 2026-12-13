import { fireEvent, screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { ProfilePage } from "@/features/portfolios/pages/profile-page"
import {
  initialSetup,
  type SetupDraft,
  type SetupDraftInput,
} from "@/features/portfolios/lib/setup-draft"
import type { Portfolio } from "@/features/portfolios/types"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"

const navigation = vi.hoisted(() => ({
  pathname: "/dashboard/profile/complete",
  push: vi.fn(),
  replace: vi.fn(),
}))
vi.mock("next/navigation", () => ({
  useRouter: () => navigation,
  usePathname: () => navigation.pathname,
}))
const origin = "https://api.vmis.test"
const country = {
  id: "10000000-0000-4000-8000-000000000002",
  name: "India",
  is_bhutan: false,
}
const organization = {
  id: "10000000-0000-4000-8000-000000000003",
  name: "YDF Community",
  country_id: country.id,
  location_id: null,
}
const identity = {
  id: "profile-owner",
  email: "profile@example.test",
  username: "profile_owner",
  first_name: "Pema",
  middle_name: null,
  last_name: "Dorji",
  full_name: "Pema Dorji",
  status: "ACTIVE" as const,
  permissions: ["profile.read", "profile.update"],
}
const initialPortfolio: Portfolio = {
  account: identity,
  roles: [{ id: "volunteer", code: "VOLUNTEER", name: "Volunteer" }],
  profile: {
    first_name: "Pema",
    middle_name: null,
    last_name: "Dorji",
    date_of_birth: null,
    gender: null,
    phone: null,
    marital_status: null,
    country_id: country.id,
    location_id: null,
    address_text: null,
  },
  country,
  location_path: [],
  membership: null,
  participation: null,
  organization_setup: {
    complete: false,
    required: true,
    pending_request_id: null,
    pending_request_name: null,
  },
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
let current: Portfolio
let draft: SetupDraft | null
let saves: SetupDraftInput[]
let saveFailures: number
let finishFailures: number
let finishes: number[]
beforeEach(() => {
  current = structuredClone(initialPortfolio)
  draft = null
  saves = []
  finishes = []
  saveFailures = 0
  finishFailures = 0
  navigation.push.mockClear()
  navigation.replace.mockClear()
  setAccessToken("synthetic-profile-access")
  server.use(
    http.get(`${origin}/api/v1/auth/me`, () =>
      HttpResponse.json({ data: identity })
    ),
    http.get(`${origin}/api/v1/me/portfolio`, () =>
      HttpResponse.json({ data: current })
    ),
    http.get(`${origin}/api/v1/me/portfolio/draft`, () =>
      HttpResponse.json({ data: draft })
    ),
    http.get(`${origin}/api/v1/me/volunteer-consent`, () =>
      HttpResponse.json({ detail: "Consent not found" }, { status: 404 })
    ),
    http.get(`${origin}/api/v1/locations/countries`, () =>
      HttpResponse.json({ data: [country], meta: { has_next: false } })
    ),
    http.get(`${origin}/api/v1/organization-types`, () =>
      HttpResponse.json({
        data: [{ id: "10000000-0000-4000-8000-000000000004", name: "School" }],
      })
    ),
    http.get(`${origin}/api/v1/onboarding/options`, () =>
      HttpResponse.json({ data: { allow_independent_volunteers: false } })
    ),
    http.get(`${origin}/api/v1/organizations`, ({ request }) => {
      const query = new URL(request.url).searchParams
      expect(query.has("country_id")).toBe(false)
      expect(query.has("location_id")).toBe(false)
      return HttpResponse.json({
        data: [organization],
        meta: { has_next: false },
      })
    }),
    http.put(`${origin}/api/v1/me/portfolio/draft`, async ({ request }) => {
      const body = (await request.json()) as SetupDraftInput
      for (const key of [
        "country",
        "countryCode",
        "dzongkhag",
        "gewog",
        "chiwog",
      ])
        expect(body.data.organization).not.toHaveProperty(key)
      saves.push(body)
      if (saveFailures-- > 0)
        return HttpResponse.json(
          { detail: "Draft save unavailable" },
          { status: 503 }
        )
      expect(body.version).toBe(draft?.version ?? 0)
      draft = {
        ...structuredClone(body),
        id: "owned-draft",
        version: body.version + 1,
        supporting_file_name: null,
      }
      return HttpResponse.json({ data: draft })
    }),
    http.post(
      `${origin}/api/v1/me/portfolio/draft/finish`,
      async ({ request }) => {
        const body = (await request.json()) as {
          version: number
          join_volunteer?: boolean
        }
        expect(body.join_volunteer).toBe(saves.at(-1)?.join_volunteer)
        finishes.push(body.version)
        expect(body.version).toBe(draft?.version)
        if (finishFailures-- > 0)
          return HttpResponse.json(
            { detail: "Finish temporarily unavailable" },
            { status: 503 }
          )
        const personal = draft!.data.personal
        current = {
          ...current,
          account: {
            ...identity,
            first_name: personal.firstName,
            full_name: `${personal.firstName} ${personal.lastName}`,
          },
          profile: {
            ...current.profile!,
            first_name: personal.firstName,
            date_of_birth: personal.dateOfBirth,
            gender: personal.gender.toUpperCase(),
            phone: personal.phone,
          },
          membership: {
            organization_id: organization.id,
            organization_name: organization.name,
            status: "PENDING",
          },
          organization_setup: {
            ...current.organization_setup!,
            complete: true,
          },
          eligibility: {
            ...current.eligibility,
            ...(body.join_volunteer && { application_status: "PENDING" }),
          },
        }
        draft = null
        return HttpResponse.json({ data: current })
      }
    )
  )
})

describe("resumable profile setup tabs", () => {
  it("shows an existing affiliation without asking the member to join again", async () => {
    current.membership = {
      organization_id: organization.id,
      organization_name: organization.name,
      status: "ACTIVE",
    }
    const user = userEvent.setup()
    renderWithProviders(<ProfilePage view="complete" />)
    await screen.findByLabelText(/First name/)
    await user.click(
      screen.getByRole("button", { name: "Organization / Institution" })
    )
    const section = screen.getByRole("region", {
      name: "Organization / Institution step",
    })
    expect(within(section).getByText(organization.name)).toBeVisible()
    expect(within(section).getByText("Active membership")).toBeVisible()
    expect(
      within(section).queryByLabelText("Message to the reviewer")
    ).not.toBeInTheDocument()
    expect(
      within(section).queryByRole("combobox", {
        name: "Organization / Institution",
      })
    ).not.toBeInTheDocument()
  })
  it("offers an independent option even when participation requires affiliation", async () => {
    const user = userEvent.setup()
    renderWithProviders(<ProfilePage view="complete" />)
    await screen.findByLabelText(/First name/)
    await user.click(
      screen.getByRole("button", { name: "Organization / Institution" })
    )
    await user.click(
      await screen.findByRole("button", {
        name: "Continue without an Organization / Institution",
      })
    )
    expect(
      screen.getByText(/You can complete your profile without an Organization/)
    ).toBeVisible()
    expect(
      screen.getByText(/current participation policy may require/)
    ).toBeVisible()
  })
  it("saves each step as a volunteer advances and includes consent", async () => {
    const user = userEvent.setup()
    renderWithProviders(<ProfilePage view="complete" />)
    await screen.findByLabelText(/First name/)
    expect(
      screen.getByRole("navigation", { name: "Profile completion progress" })
    ).toHaveTextContent("Consent")
    await user.click(screen.getByRole("button", { name: "Next" }))
    await waitFor(() => expect(draft?.step).toBe("organization"))
    await user.click(screen.getByRole("button", { name: "Next" }))
    await waitFor(() => expect(draft?.step).toBe("consent"))
  })

  it("omits consent for a coordinator who is not a volunteer", async () => {
    current.eligibility.volunteer_role = false
    current.roles = [
      {
        id: "coordinator",
        code: "CLUSTER_COORDINATOR",
        name: "Cluster Coordinator",
      },
    ]
    const user = userEvent.setup()
    renderWithProviders(<ProfilePage view="complete" />)
    await screen.findByLabelText(/First name/)
    expect(
      screen.getByRole("navigation", { name: "Profile completion progress" })
    ).not.toHaveTextContent("Consent")
    await user.click(screen.getByRole("button", { name: "Next" }))
    await waitFor(() => expect(draft?.step).toBe("organization"))
    await user.click(screen.getByRole("button", { name: "Next" }))
    await waitFor(() => expect(draft?.step).toBe("review"))
    expect(screen.queryByText("Guardian consent")).not.toBeInTheDocument()
  })
  it("retains partial guardian details and the consent tab in a saved draft", async () => {
    current.account = {
      ...current.account,
      permissions: [...current.account.permissions, "files.upload"],
    }
    server.use(
      http.get(`${origin}/api/v1/onboarding/options`, () =>
        HttpResponse.json({
          data: {
            allow_independent_volunteers: false,
            consent_policy: "ALL",
            consent_age_threshold: 18,
          },
        })
      )
    )
    const user = userEvent.setup()
    const view = renderWithProviders(<ProfilePage view="complete" />)
    await user.click(await screen.findByRole("button", { name: "Consent" }))
    await user.type(
      await screen.findByLabelText(/Parent or guardian name/),
      "Saved guardian"
    )
    await user.type(
      screen.getByLabelText(/Guardian phone number/, { selector: "input" }),
      "12"
    )
    await user.click(screen.getByRole("button", { name: "Save progress" }))
    await waitFor(() => expect(draft?.step).toBe("consent"))
    expect(draft?.data.consent?.guardianName).toBe("Saved guardian")
    expect(finishes).toEqual([])
    view.unmount()
    renderWithProviders(<ProfilePage view="complete" />)
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Consent" })).toHaveAttribute(
        "aria-current",
        "step"
      )
    )
    expect(await screen.findByLabelText(/Parent or guardian name/)).toHaveValue(
      "Saved guardian"
    )
    expect(
      screen.getByLabelText(/Guardian phone number/, { selector: "input" })
    ).toHaveValue("12")
  })
  it("collects location for an organization request while keeping affiliation selection unfiltered", async () => {
    current.country = null
    current.profile!.country_id = null
    const submitted: Record<string, unknown>[] = []
    server.use(
      http.post(
        `${origin}/api/v1/organization-registration-requests`,
        async ({ request }) => {
          const body = (await request.json()) as Record<string, unknown>
          submitted.push(body)
          current.organization_setup = {
            complete: true,
            required: true,
            pending_request_id: "owned-request",
            pending_request_name: "New school",
          }
          return HttpResponse.json({
            data: { id: "owned-request", ...body, status: "PENDING" },
          })
        }
      )
    )
    const user = userEvent.setup()
    renderWithProviders(<ProfilePage view="organization" />)
    await user.click(
      await screen.findByRole("button", {
        name: /Request to add an Organization \/ Institution/i,
      })
    )
    const requestCountry = await screen.findByRole("combobox", {
      name: /^Country/,
    })
    await user.click(requestCountry)
    await user.click(await screen.findByRole("option", { name: "India" }))
    await user.type(
      screen.getByLabelText(/Organization \/ Institution name/i),
      "New school"
    )
    await user.click(
      screen.getByRole("combobox", {
        name: /Organization \/ Institution type/i,
      })
    )
    await user.click(await screen.findByRole("option", { name: "School" }))
    await user.click(
      screen.getByRole("combobox", { name: /Registration status/ })
    )
    await user.click(
      await screen.findByRole("option", { name: "Not registered" })
    )
    expect(
      screen.queryByRole("textbox", { name: /Organization address/ })
    ).not.toBeInTheDocument()
    await user.click(
      screen.getByRole("button", {
        name: /Send organization \/ institution request/i,
      })
    )
    await waitFor(() =>
      expect(navigation.push).toHaveBeenCalledWith(
        "/dashboard/my-organizations?tab=requests"
      )
    )
    expect(submitted).toHaveLength(1)
    expect(submitted[0]).toMatchObject({
      country_id: country.id,
      location_id: null,
      organization_name: "New school",
    })
  })

  it("retains incomplete values across tabs, failed saves and leaving and returning", async () => {
    saveFailures = 1
    const user = userEvent.setup()
    const ui = renderWithProviders(<ProfilePage view="complete" />)
    const firstName = await screen.findByLabelText(/First name/)
    await user.clear(firstName)
    await user.type(firstName, "Updated")
    await user.type(
      screen.getByLabelText(/Contact number/, { selector: "input" }),
      "12"
    )
    await user.click(
      screen.getByRole("button", { name: "Organization / Institution" })
    )
    const organizationPanel = within(
      screen.getByRole("region", { name: "Organization / Institution step" })
    )
    for (const label of [/Country/, /Dzongkhag/, /Gewog/, /Chiwog/])
      expect(organizationPanel.queryByLabelText(label)).not.toBeInTheDocument()
    await user.click(
      await screen.findByRole("button", {
        name: /Request to add an Organization \/ Institution/i,
      })
    )
    await user.type(
      screen.getByLabelText(/Organization \/ Institution name/i),
      "Unfinished school"
    )
    await user.click(screen.getByRole("button", { name: "Review" }))
    expect(
      await screen.findByText(
        "Some required details are still missing. You can save this draft now and finish later."
      )
    ).toBeVisible()
    await user.click(screen.getByRole("button", { name: /Personal/ }))
    expect(firstName).toHaveValue("Updated")
    expect(
      screen.getByLabelText(/Contact number/, { selector: "input" })
    ).toHaveValue("12")
    await user.click(
      screen.getByRole("button", { name: "Organization / Institution" })
    )
    expect(
      screen.getByLabelText(/Organization \/ Institution name/i)
    ).toHaveValue("Unfinished school")
    await user.click(screen.getByRole("button", { name: "Save progress" }))
    expect(await screen.findByText("Draft save unavailable")).toBeVisible()
    expect(
      screen.getByLabelText(/Organization \/ Institution name/i)
    ).toHaveValue("Unfinished school")
    await user.click(screen.getByRole("button", { name: "Save progress" }))
    await waitFor(() =>
      expect(screen.getByRole("status")).toHaveTextContent("Progress saved")
    )
    expect(saves.at(-1)?.data.personal.phone).toBe("+97512")
    expect(current.profile?.first_name).toBe("Pema")
    expect(finishes).toEqual([])
    await user.click(screen.getByRole("button", { name: "Cancel" }))
    await waitFor(() =>
      expect(navigation.push).toHaveBeenCalledWith("/dashboard/profile")
    )
    ui.rerender(<ProfilePage />)
    await screen.findByRole("heading", { name: "Pema Dorji" })
    ui.rerender(<ProfilePage view="complete" />)
    await waitFor(() =>
      expect(
        screen.getByRole("button", { name: "Organization / Institution" })
      ).toHaveAttribute("aria-current", "step")
    )
    expect(
      await screen.findByLabelText(/Organization \/ Institution name/i)
    ).toHaveValue("Unfinished school")
    await user.click(screen.getByRole("button", { name: /Personal/ }))
    expect(screen.getByLabelText(/First name/)).toHaveValue("Updated")
    expect(screen.getByLabelText(/Date of birth/)).toHaveValue("")
  }, 20_000)

  it("validates only on Finish and retains the saved version when a final submission fails", async () => {
    finishFailures = 1
    current.roles = [{ id: "basic", code: "USER", name: "User" }]
    current.eligibility.volunteer_role = false
    current.profile!.nationality_country_id = country.id
    const user = userEvent.setup()
    const ui = renderWithProviders(
      <ProfilePage view="complete" joinVolunteer />
    )
    await screen.findByRole("button", { name: "Review" })
    await user.click(screen.getByRole("button", { name: "Review" }))
    await user.click(screen.getByRole("button", { name: "Submit application" }))
    expect(screen.getByRole("button", { name: /Personal/ })).toHaveAttribute(
      "aria-current",
      "step"
    )
    expect(finishes).toEqual([])
    fireEvent.change(screen.getByLabelText(/Date of birth/), {
      target: { value: "2000-01-01" },
    })
    await user.click(screen.getByRole("combobox", { name: /Gender/ }))
    await user.click(await screen.findByRole("option", { name: "Other" }))
    await user.type(
      screen.getByLabelText(/Contact number/, { selector: "input" }),
      "17123456"
    )
    await user.click(
      screen.getByRole("button", { name: "Organization / Institution" })
    )
    await user.click(
      screen.getByRole("combobox", { name: "Organization / Institution" })
    )
    await user.click(
      await screen.findByRole("option", { name: organization.name })
    )
    await user.click(screen.getByRole("button", { name: "Review" }))
    expect(
      within(screen.getByRole("region", { name: "Review step" })).getByText(
        organization.name
      )
    ).toBeVisible()
    await user.click(screen.getByRole("button", { name: "Submit application" }))
    expect(
      await screen.findByText("Finish temporarily unavailable")
    ).toBeVisible()
    expect(draft?.version).toBe(1)
    await user.click(screen.getByRole("button", { name: "Submit application" }))
    await waitFor(() =>
      expect(navigation.push).toHaveBeenCalledWith("/dashboard/profile")
    )
    expect(finishes).toEqual([1, 2])
    expect(saves.map((value) => value.version)).toEqual([0, 1])
    expect(draft).toBeNull()
    expect(saves.every((save) => save.join_volunteer === true)).toBe(true)
    ui.rerender(<ProfilePage />)
    expect(
      await screen.findByText("Volunteer application pending")
    ).toBeVisible()
    expect(
      screen.queryByRole("link", { name: "Join as a volunteer" })
    ).toBeNull()
  }, 20_000)

  it("keeps local edits on a version conflict until reload is explicitly confirmed", async () => {
    const user = userEvent.setup()
    renderWithProviders(<ProfilePage view="complete" />)
    const firstName = await screen.findByLabelText(/First name/)
    await user.clear(firstName)
    await user.type(firstName, "Local edit")
    server.use(
      http.put(`${origin}/api/v1/me/portfolio/draft`, () => {
        const data = initialSetup(current)
        data.personal.firstName = "Remote edit"
        draft = {
          id: "owned-draft",
          version: 2,
          step: "personal",
          data,
          organization_request_id: null,
          supporting_file_id: null,
          supporting_file_name: null,
        }
        return HttpResponse.json(
          { detail: "This draft changed in another session" },
          { status: 409 }
        )
      })
    )
    await user.click(screen.getByRole("button", { name: "Save progress" }))
    expect(
      await screen.findByText("This draft changed in another session")
    ).toBeVisible()
    expect(firstName).toHaveValue("Local edit")
    await user.click(screen.getByRole("button", { name: "Reload saved draft" }))
    expect(firstName).toHaveValue("Local edit")
    await user.click(screen.getByRole("button", { name: "Reload draft" }))
    await waitFor(() => expect(firstName).toHaveValue("Remote edit"))
  })

  it("can save partial hidden-tab entries from the leave confirmation", async () => {
    const user = userEvent.setup()
    renderWithProviders(<ProfilePage view="complete" />)
    const firstName = await screen.findByLabelText(/First name/)
    await user.clear(firstName)
    await user.click(screen.getByRole("button", { name: "Review" }))
    await user.click(screen.getByRole("button", { name: "Cancel" }))
    const dialog = await screen.findByRole("alertdialog")
    await user.click(
      within(dialog).getByRole("button", { name: "Save and close" })
    )
    await waitFor(() =>
      expect(navigation.push).toHaveBeenCalledWith("/dashboard/profile")
    )
    expect(saves[0].data.personal.firstName).toBe("")
    expect(saves[0].step).toBe("review")
    expect(finishes).toEqual([])
  })
})
