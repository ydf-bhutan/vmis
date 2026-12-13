import { screen, within, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { MyOrganizationsPage } from "@/features/organization-memberships/pages/my-organizations-page"
import { OwnMembershipPage } from "@/features/organization-memberships/pages/own-membership-page"
import { OwnOrganizationRequestPage } from "@/features/organization-memberships/pages/own-organization-request-page"
import { ProfilePage } from "@/features/portfolios/pages/profile-page"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"

const navigation = vi.hoisted(() => ({
  push: vi.fn(),
  replace: vi.fn(),
  pathname: "/dashboard/my-organizations",
}))
vi.mock("next/navigation", () => ({
  useRouter: () => navigation,
  usePathname: () => navigation.pathname,
}))
const origin = "https://api.vmis.test"
const date = "2026-10-30T12:00:00Z"
const owner = {
  id: "owner",
  email: "owner@example.test",
  first_name: "Pema",
  last_name: "Dorji",
  full_name: "Pema Dorji",
  username: "pema",
  status: "ACTIVE",
  permissions: ["profile.read", "profile.update", "files.upload"],
}
const portfolio = {
  account: owner,
  roles: [{ id: "volunteer", code: "VOLUNTEER", name: "Volunteer" }],
  profile: {
    first_name: "Pema",
    date_of_birth: "2000-01-01",
    gender: "OTHER",
    phone: "+97517123456",
    country_id: null,
    location_id: null,
  },
  participation: null,
  country: null,
  location_path: [],
  membership: null,
  organization_setup: {
    complete: true,
    required: true,
    pending_request_id: null,
    pending_request_name: null,
  },
  eligibility: {
    volunteer_role: true,
    profile_complete: true,
    consent_required: true,
    consent_status: "PENDING",
    organization_membership_status: "PENDING",
    eligible_for_participation: false,
  },
  organization_assignments: [],
  administrative_area_assignments: [],
}
const baseMember = {
  organization_id: "org",
  organization_name: "Community institution",
  user_id: owner.id,
  membership_type: "AFFILIATION",
  created_at: date,
  updated_at: date,
  joined_at: date,
  left_at: null,
  approved_by_user_id: null,
  review_comment: null,
  reviewed_at: null,
}
const country = {
  id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
  name: "India",
  is_bhutan: false,
  structured_locations_enabled: false,
  is_active: true,
}
const type = { id: "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb", name: "School" }
function page(data: unknown[]) {
  return HttpResponse.json({
    data,
    meta: {
      page: 1,
      page_size: 20,
      total_items: data.length,
      total_pages: data.length ? 1 : 0,
      has_next: false,
      has_previous: false,
    },
  })
}
beforeEach(() => {
  vi.clearAllMocks()
  setAccessToken("synthetic-owner-token")
  server.use(
    http.get(`${origin}/api/v1/auth/me`, () =>
      HttpResponse.json({ data: owner })
    ),
    http.get(`${origin}/api/v1/me/portfolio`, () =>
      HttpResponse.json({ data: portfolio })
    ),
    http.get(`${origin}/api/v1/me/organizations`, () => page([])),
    http.get(`${origin}/api/v1/locations/countries`, () => page([])),
    http.get(
      `${origin}/api/v1/me/volunteer-consent/document-url`,
      ({ request }) => {
        expect(new URL(request.url).searchParams.get("preview")).toBe("true")
        return HttpResponse.json({
          data: {
            download_url: "https://storage.example.test/consent.pdf",
            expires_at: "2099-01-01T00:00:00Z",
          },
        })
      }
    )
  )
})

describe("owner organization workspace", () => {
  it("shows a combined member and coordinator entry with a management link", async () => {
    const logoRequests: string[] = []
    server.use(
      http.get(`${origin}/api/v1/organizations/:id/logo-url`, ({ params }) => {
        logoRequests.push(String(params.id))
        return HttpResponse.json({
          data: { download_url: "https://storage.example.test/logo.png" },
        })
      }),
      http.get(`${origin}/api/v1/me/organizations`, () =>
        page([
          {
            organization_id: "org",
            organization_name: "Community institution",
            logo_file_id: "logo-id",
            coordinator: true,
            can_manage: true,
            membership: {
              ...baseMember,
              id: "membership",
              status: "ACTIVE",
              is_primary: true,
            },
          },
        ])
      )
    )
    renderWithProviders(<MyOrganizationsPage />)
    const table = await screen.findByRole("table", {
      name: "My Organizations / Institutions",
    })
    expect(await within(table).findByText("Coordinator")).toBeVisible()
    expect(within(table).getByText("Member")).toBeVisible()
    expect(within(table).getByRole("link", { name: "Manage" })).toHaveAttribute(
      "href",
      "/dashboard/my-organizations/manage/org"
    )
    expect(within(table).getAllByText("Community institution")).toHaveLength(1)
    await waitFor(() => expect(logoRequests).toContain("org"))
  })
  it("retains a failed leave action, confirms the retry, and moves memberships into history", async () => {
    let status = "ACTIVE",
      attempts = 0
    server.use(
      http.get(`${origin}/api/v1/me/organizations`, () =>
        page(
          status === "ACTIVE"
            ? [
                {
                  organization_id: "org",
                  organization_name: "Community institution",
                  membership: {
                    ...baseMember,
                    id: "membership",
                    status,
                    is_primary: true,
                  },
                  coordinator: false,
                  can_manage: false,
                },
              ]
            : []
        )
      ),
      http.get(`${origin}/api/v1/me/organization-memberships/membership`, () =>
        HttpResponse.json({
          data: {
            ...baseMember,
            id: "membership",
            organization_name: "Community institution",
            status,
            is_primary: status === "ACTIVE",
            reviewed_at: null,
            review_comment: null,
            review_comment_html: null,
            version: 1,
            actions: [],
          },
        })
      ),
      http.get(
        `${origin}/api/v1/me/organization-memberships`,
        ({ request }) => {
          const current =
            new URL(request.url).searchParams.get("current") === "true"
          return page(
            current === (status === "ACTIVE")
              ? [
                  {
                    ...baseMember,
                    id: "membership",
                    status,
                    is_primary: status === "ACTIVE",
                  },
                ]
              : []
          )
        }
      ),
      http.post(
        `${origin}/api/v1/me/organization-memberships/membership/leave`,
        () => {
          if (++attempts === 1)
            return HttpResponse.json(
              { detail: "Leave temporarily unavailable" },
              { status: 503 }
            )
          status = "LEFT"
          return HttpResponse.json({
            data: {
              ...baseMember,
              id: "membership",
              status,
              is_primary: false,
            },
          })
        }
      )
    )
    const user = userEvent.setup()
    renderWithProviders(<MyOrganizationsPage />)
    await user.click(
      await screen.findByRole("button", {
        name: "Actions for Community institution",
      })
    )
    await user.click(
      await screen.findByRole("menuitem", {
        name: /Leave organization \/ institution/i,
      })
    )
    const dialog = await screen.findByRole("alertdialog")
    await user.click(within(dialog).getByRole("button", { name: "Confirm" }))
    expect(await within(dialog).findByRole("alert")).toHaveTextContent(
      "Leave temporarily unavailable"
    )
    expect(
      screen.getByRole("link", { name: "Community institution", hidden: true })
    ).toBeInTheDocument()
    await user.click(within(dialog).getByRole("button", { name: "Confirm" }))
    expect(
      await screen.findByRole("heading", { name: "No current memberships" })
    ).toBeVisible()
    await user.click(
      screen.getByRole("button", {
        name: "Membership view: Current memberships & join requests",
      })
    )
    await user.click(
      await screen.findByRole("menuitemradio", { name: "Past memberships" })
    )
    expect(
      await screen.findByRole("cell", { name: "Community institution" })
    ).toBeVisible()
    expect(
      screen.queryByRole("button", {
        name: /Leave organization \/ institution/i,
      })
    ).not.toBeInTheDocument()
    expect(
      screen.getByRole("table", {
        name: /Organization \/ Institution memberships/i,
      })
    ).toBeVisible()
    expect(
      screen.getByRole("columnheader", { name: "Review feedback" })
    ).toBeVisible()
    await user.click(
      screen.getByRole("button", { name: "View details Community institution" })
    )
    expect(
      screen.queryByRole("menuitem", {
        name: /Leave organization \/ institution/i,
      })
    ).not.toBeInTheDocument()
    expect(navigation.push).toHaveBeenCalledWith(
      "/dashboard/my-organizations/memberships/membership"
    )
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument()
    expect(attempts).toBe(2)
  })

  it("loads membership feedback and history directly as a full page", async () => {
    server.use(
      http.get(`${origin}/api/v1/me/organization-memberships/rejected`, () =>
        HttpResponse.json({
          data: {
            ...baseMember,
            id: "rejected",
            status: "REJECTED",
            is_primary: false,
            version: 2,
            review_comment: "We could not confirm your affiliation.",
            review_comment_html:
              "<p>We could not confirm your <strong>affiliation</strong>.</p>",
            actions: [
              {
                id: "decision",
                action: "REJECTED",
                comment: "We could not confirm your affiliation.",
                created_at: date,
                actor_user_id: null,
              },
            ],
          },
        })
      )
    )
    renderWithProviders(
      <OwnMembershipPage id="rejected" application="cluster" />
    )
    expect(
      await screen.findByRole("heading", { name: "Membership details" })
    ).toBeVisible()
    expect(
      await screen.findByRole("heading", { name: "Community institution" })
    ).toBeVisible()
    const history = screen.getByRole("button", { name: "Request history" })
    expect(history).toHaveAttribute("aria-expanded", "false")
    await userEvent.click(history)
    expect(history).toHaveAttribute("aria-expanded", "true")
    expect(
      screen.getByText("affiliation", { selector: "strong" })
    ).toBeVisible()
    expect(
      screen.getByText("We could not confirm your affiliation.")
    ).toBeVisible()
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole("button", { name: "Back" }))
    expect(navigation.push).toHaveBeenCalledWith(
      "/dashboard/my-organizations?application=cluster"
    )
  })

  it("shows organization request feedback and resubmits the same corrected request", async () => {
    let row = {
      id: "request",
      registration_status: "NOT_REGISTERED",
      organization_name: "New school",
      organization_type_id: type.id,
      country_id: country.id,
      location_id: null,
      logo_file_id: null,
      supporting_file_id: null,
      email: null,
      phone: null,
      status: "REVISION_REQUIRED",
      review_comment: "Correct the institution name.",
      submitted_at: date,
      reviewed_at: date,
      created_at: date,
      updated_at: date,
      actions: [
        {
          id: "review",
          action: "REVISION_REQUESTED",
          comment: "Correct the institution name.",
          created_at: date,
          actor_user_id: null,
        },
      ],
    }
    let patch: Record<string, unknown> | undefined
    let rejectFirst = true
    server.use(
      http.get(
        `${origin}/api/v1/me/organization-registration-requests/request`,
        () => HttpResponse.json({ data: row })
      ),
      http.get(`${origin}/api/v1/locations/countries/${country.id}`, () =>
        HttpResponse.json({ data: country })
      ),
      http.get(`${origin}/api/v1/locations/countries/${country.id}/types`, () =>
        HttpResponse.json({ data: [] })
      ),
      http.get(`${origin}/api/v1/locations/countries`, () => page([country])),
      http.get(`${origin}/api/v1/organization-types`, () =>
        HttpResponse.json({ data: [type] })
      ),
      http.get(`${origin}/api/v1/onboarding/options`, () =>
        HttpResponse.json({ data: { allow_independent_volunteers: true } })
      ),
      http.patch(
        `${origin}/api/v1/me/organization-registration-requests/request`,
        async ({ request }) => {
          patch = (await request.json()) as Record<string, unknown>
          if (rejectFirst) {
            rejectFirst = false
            return HttpResponse.json(
              {
                detail: [
                  {
                    loc: ["body", "website_url"],
                    msg: "Value error, Confirm the website link.",
                  },
                ],
              },
              { status: 422 }
            )
          }
          row = { ...row, organization_name: String(patch.organization_name) }
          return HttpResponse.json({ data: row })
        }
      ),
      http.post(
        `${origin}/api/v1/me/organization-registration-requests/request/resubmit`,
        () => {
          row = { ...row, status: "PENDING" }
          return HttpResponse.json({ data: row })
        }
      )
    )
    const user = userEvent.setup()
    renderWithProviders(<OwnOrganizationRequestPage id="request" />)
    expect(
      (await screen.findAllByText("Correct the institution name.")).length
    ).toBeGreaterThan(0)
    await user.click(screen.getByRole("button", { name: "Edit and resubmit" }))
    const name = await screen.findByLabelText(
      /Organization \/ Institution name/i
    )
    await user.clear(name)
    await user.type(name, "Corrected school")
    expect(
      screen.queryByRole("button", { name: "Use a listed organization" })
    ).not.toBeInTheDocument()
    expect(
      screen.queryByRole("button", { name: "Continue without an organization" })
    ).not.toBeInTheDocument()
    await user.click(screen.getByRole("button", { name: "Save and resubmit" }))
    const website = screen.getByLabelText(/Website link/)
    await waitFor(() => expect(website).toHaveAttribute("aria-invalid", "true"))
    await waitFor(() => expect(website).toHaveFocus())
    expect(name).toHaveValue("Corrected school")
    await user.type(website, "https://example.org")
    expect(website).toHaveAttribute("aria-invalid", "false")
    await user.click(screen.getByRole("button", { name: "Save and resubmit" }))
    expect(
      await screen.findByText(
        "Your request was sent and is awaiting review. You can return here for updates."
      )
    ).toBeVisible()
    expect(patch).toMatchObject({
      organization_name: "Corrected school",
      country_id: country.id,
    })
    expect(patch).not.toHaveProperty("address_text")
  })

  it("keeps organization controls out of the consent editor", async () => {
    server.use(
      http.get(`${origin}/api/v1/me/volunteer-consent`, () =>
        HttpResponse.json({
          data: {
            id: "consent",
            status: "PENDING",
            document_file_id: "file",
            guardian_name: "Parent",
            submitted_at: date,
            guardian_relationship: "Parent",
            guardian_phone: "+97517123456",
            actions: [
              {
                id: "submitted-consent",
                action: "SUBMITTED",
                created_at: date,
                actor_user_id: null,
                comment: null,
              },
            ],
          },
        })
      )
    )
    renderWithProviders(<ProfilePage view="participation" />)
    expect(
      await screen.findByText("Your consent was sent and is awaiting review.")
    ).toBeVisible()
    expect(screen.getByRole("heading", { name: "Consent form" })).toBeVisible()
    expect(await screen.findByTitle("Consent form preview")).toHaveAttribute(
      "src",
      "https://storage.example.test/consent.pdf#view=FitH&navpanes=0"
    )
    expect(
      screen.getByRole("link", { name: "Open in new tab" })
    ).toHaveAttribute("rel", "noopener noreferrer")
    expect(
      screen.getByRole("heading", { name: "Parent / guardian details" })
    ).toBeVisible()
    expect(screen.getByText("+97517123456")).toBeVisible()
    expect(
      screen.queryByRole("heading", { name: "Review feedback" })
    ).not.toBeInTheDocument()
    const history = screen.getByRole("button", { name: "Request history" })
    expect(history).toHaveAttribute("aria-expanded", "false")
    await userEvent.click(history)
    expect(await screen.findByText("Submitted", { exact: true })).toBeVisible()
    expect(screen.queryByText("Organization approval")).not.toBeInTheDocument()
    expect(
      screen.queryByRole("combobox", { name: /Organization/ })
    ).not.toBeInTheDocument()
    expect(
      screen.queryByRole("button", { name: /Save participation/ })
    ).not.toBeInTheDocument()
  })

  it("retains consent corrections after a failed resubmission and keeps the owned document", async () => {
    let status = "REVISION_REQUIRED",
      attempts = 0
    let submitted: Record<string, unknown> | undefined
    const current = () => ({
      id: "consent",
      status,
      document_file_id: "owned-file",
      guardian_name: "Guardian",
      guardian_relationship: "Parent",
      guardian_phone: "+97517123456",
      guardian_email: null,
      review_comment: "Correct the guardian name.",
      submitted_at: date,
      actions: [],
    })
    server.use(
      http.get(`${origin}/api/v1/me/volunteer-consent`, () =>
        HttpResponse.json({ data: current() })
      ),
      http.patch(
        `${origin}/api/v1/me/volunteer-consent`,
        async ({ request }) => {
          submitted = (await request.json()) as Record<string, unknown>
          return HttpResponse.json({ data: current() })
        }
      ),
      http.post(`${origin}/api/v1/me/volunteer-consent/resubmit`, () => {
        if (++attempts === 1)
          return HttpResponse.json(
            { detail: "Consent review unavailable" },
            { status: 503 }
          )
        status = "PENDING"
        return HttpResponse.json({ data: current() })
      })
    )
    const user = userEvent.setup()
    renderWithProviders(<ProfilePage view="participation" />)
    const name = await screen.findByLabelText(/Parent or guardian name/)
    await user.clear(name)
    await user.type(name, "Updated guardian")
    await user.click(screen.getByRole("button", { name: "Save and resubmit" }))
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Consent review unavailable"
    )
    expect(name).toHaveValue("Updated guardian")
    await user.click(screen.getByRole("button", { name: "Save and resubmit" }))
    expect(
      await screen.findByText("Your consent was sent and is awaiting review.")
    ).toBeVisible()
    expect(submitted).toMatchObject({
      guardian_name: "Updated guardian",
      document_file_id: "owned-file",
    })
    expect(attempts).toBe(2)
  })
})
