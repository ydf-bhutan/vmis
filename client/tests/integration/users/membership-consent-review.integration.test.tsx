import { act, screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { MembershipDetails } from "@/features/organization-memberships/pages/membership-review-page"
import type { MembershipConsentSummary } from "@/features/organization-memberships/types/membership-review"
import { ConsentReviewPage } from "@/features/volunteer-consents/pages/consent-review-page"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }))
const origin = "https://api.vmis.test/api/v1"
const date = "2026-11-01T06:00:00Z"
const permissionCodes = [
  "organizations.memberships.read_scoped",
  "organizations.memberships.review",
  "volunteers.consents.read_scoped",
  "volunteers.consents.verify",
  "volunteers.consents.request_revision",
  "volunteers.consents.reject",
]
const applicant = {
  user_id: "volunteer",
  username: "karma",
  email: "karma@example.test",
  first_name: "Karma",
  last_name: "Wangmo",
  account_status: "ACTIVE",
  profile: null,
  volunteering: null,
  country_name: null,
  address_path: [],
  eligibility: { email_verified: true },
}
function fixtures() {
  const consent = {
    id: "consent",
    volunteer_user_id: "volunteer",
    organization_id: "organization",
    organization_name: "Community institution",
    related_membership_id: "membership" as string | null,
    status: "PENDING",
    submitted_at: date,
    reviewed_at: null,
    reviewed_by_user_id: null,
    guardian_name: "Sonam Wangmo",
    guardian_relationship: "Parent",
    guardian_phone: "+97517123456",
    guardian_email: null,
    document_file_id: "document",
    review_comment: null,
    updated_at: date,
    can_review: true,
    applicant,
    actions: [
      {
        id: "consent-action",
        action: "SUBMITTED",
        actor_user_id: "volunteer",
        created_at: date,
        comment: null,
      },
    ],
  }
  const member = {
    id: "membership",
    user_id: "volunteer",
    organization_id: "organization",
    organization_name: "Community institution",
    applicant_name: "Karma Wangmo",
    avatar_file_id: null as string | null,
    status: "PENDING",
    version: 3,
    created_at: date,
    can_review: true,
    consent_required: true,
    consent: {
      id: consent.id,
      status: consent.status,
      guardian_name: consent.guardian_name,
      guardian_relationship: consent.guardian_relationship,
      submitted_at: consent.submitted_at,
      reviewed_at: consent.reviewed_at,
    } as MembershipConsentSummary | null,
    applicant,
    actions: [
      {
        id: "member-action",
        action: "SUBMITTED",
        actor_user_id: "volunteer",
        created_at: date,
        comment: null,
      },
    ],
  }
  return { consent, member }
}
let data: ReturnType<typeof fixtures>
let permissions: string[]
let reviewerId: string
let membershipError: number
let consentError: number
let failDecision: boolean
let memberReads: number
let previewError: number
let previewReads: number
let writes: { path: string; body: unknown }[]
beforeEach(() => {
  setAccessToken("synthetic-review-token")
  data = fixtures()
  permissions = [...permissionCodes]
  reviewerId = "reviewer"
  membershipError = consentError = memberReads = 0
  previewError = previewReads = 0
  failDecision = false
  writes = []
  server.use(
    http.get(`${origin}/auth/me`, () =>
      HttpResponse.json({
        data: {
          id: reviewerId,
          username: "reviewer",
          email: "reviewer@example.test",
          status: "ACTIVE",
          permissions,
        },
      })
    ),
    http.get(
      `${origin}/coordinator/organization-memberships/membership`,
      () => {
        memberReads++
        return membershipError
          ? HttpResponse.json(
              { detail: "Membership access changed" },
              { status: membershipError }
            )
          : HttpResponse.json({ data: data.member })
      }
    ),
    http.get(
      `${origin}/:mode/volunteer-consents/consent/document-url`,
      ({ request }) => {
        previewReads++
        expect(new URL(request.url).searchParams.get("preview")).toBe("true")
        return previewError
          ? HttpResponse.json(
              { detail: "Preview access changed" },
              { status: previewError }
            )
          : HttpResponse.json({
              data: {
                download_url: "https://storage.vmis.test/consent.pdf",
                expires_at: "2099-01-01T00:00:00Z",
              },
            })
      }
    ),
    http.get(`${origin}/:mode/volunteer-consents/consent`, () =>
      consentError
        ? HttpResponse.json(
            { detail: "Consent access changed" },
            { status: consentError }
          )
        : HttpResponse.json({ data: data.consent })
    ),
    http.post(
      `${origin}/:mode/volunteer-consents/consent/verify`,
      async ({ request }) => {
        writes.push({
          path: new URL(request.url).pathname,
          body: await request.json(),
        })
        data.consent.status = "VERIFIED"
        data.consent.can_review = false
        return HttpResponse.json({ data: data.consent })
      }
    ),
    http.post(
      `${origin}/coordinator/organization-memberships/membership/:action`,
      async ({ request, params }) => {
        writes.push({
          path: new URL(request.url).pathname,
          body: await request.json(),
        })
        if (failDecision)
          return HttpResponse.json(
            { detail: "This request changed. Reload it before reviewing." },
            { status: 409 }
          )
        data.member.status =
          params.action === "approve"
            ? "ACTIVE"
            : params.action === "reject"
              ? "REJECTED"
              : "REVISION_REQUIRED"
        data.member.can_review = false
        return HttpResponse.json({ data: data.member })
      }
    )
  )
})

function renderReview(
  source: "membership" | "consent" = "membership",
  mode: "admin" | "coordinator" = "coordinator"
) {
  const close = vi.fn()
  const view = renderWithProviders(
    source === "membership" ? (
      <MembershipDetails id="membership" onClose={close} />
    ) : (
      <ConsentReviewPage id="consent" mode={mode} onClose={close} />
    )
  )
  return { ...view, close }
}
async function ready() {
  await screen.findByRole(
    "button",
    { name: "View full applicant profile" },
    { timeout: 5000 }
  )
  expect(
    screen.queryByRole("heading", { name: "Applicant details" })
  ).not.toBeInTheDocument()
}

describe("separate membership and consent review pages", () => {
  it("shows consent identity once and keeps additional profile details in one disclosure", async () => {
    const user = userEvent.setup()
    renderReview("consent")
    await ready()
    expect(screen.queryByText("Date of birth")).not.toBeInTheDocument()
    await user.click(
      screen.getByRole("button", { name: "View full applicant profile" })
    )
    expect(screen.getByText("Date of birth")).toBeVisible()
    expect(screen.getAllByText("Karma Wangmo", { exact: true })).toHaveLength(1)
    expect(
      screen.getAllByText("karma@example.test", { exact: true })
    ).toHaveLength(1)
    expect(
      screen.getAllByText("Community institution", { exact: true })
    ).toHaveLength(1)
    expect(
      screen.getAllByText("Awaiting review", { exact: true })
    ).toHaveLength(1)
    expect(
      screen.queryByText("Full name", { exact: true })
    ).not.toBeInTheDocument()
    expect(screen.queryByText("Submitted", { exact: true })).toBeInTheDocument()
  })

  it("shows a read-only consent preview and records membership acceptance only", async () => {
    const user = userEvent.setup()
    renderReview()
    await ready()
    expect(
      screen.getByRole("heading", { name: "Review membership request" })
    ).toBeVisible()
    expect(screen.getByText("Sonam Wangmo")).toBeVisible()
    expect(
      screen.queryByRole("button", { name: "Consent history" })
    ).not.toBeInTheDocument()
    expect(screen.getByRole("link", { name: "View consent" })).toHaveAttribute(
      "href",
      "/dashboard/volunteer-consents/consent"
    )
    expect(
      screen.queryByRole("button", { name: /Verify consent/i })
    ).not.toBeInTheDocument()
    expect(
      screen.queryByRole("button", { name: "Request Changes" })
    ).not.toBeInTheDocument()
    expect(
      screen.queryByRole("button", { name: "Reject" })
    ).not.toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Other actions" })).toBeVisible()
    await user.click(screen.getByRole("button", { name: "Accept membership" }))
    await user.click(
      within(screen.getByRole("alertdialog")).getByRole("button", {
        name: "Accept membership",
      })
    )
    await waitFor(() =>
      expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument()
    )
    expect(writes).toEqual([
      {
        path: "/api/v1/coordinator/organization-memberships/membership/approve",
        body: { version: 3 },
      },
    ])
  })

  it("records consent verification only and links back to the authorized membership", async () => {
    const user = userEvent.setup()
    const { close } = renderReview("consent")
    await ready()
    expect(
      screen.getByRole("heading", { name: "Parent / Guardian Consent" })
    ).toBeVisible()
    expect(
      screen.getByRole("link", { name: "View membership" })
    ).toHaveAttribute("href", "/dashboard/organization-memberships/membership")
    expect(memberReads).toBe(0)
    expect(
      screen.queryByRole("heading", { name: "Membership decision" })
    ).not.toBeInTheDocument()
    expect(
      screen.queryByRole("button", { name: "Accept membership" })
    ).not.toBeInTheDocument()
    await user.click(screen.getByRole("button", { name: /Verify consent/i }))
    await user.click(
      within(screen.getByRole("alertdialog")).getByRole("button", {
        name: /Verify consent/i,
      })
    )
    await waitFor(() =>
      expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument()
    )
    expect(writes).toEqual([
      {
        path: "/api/v1/coordinator/volunteer-consents/consent/verify",
        body: { expected_updated_at: date },
      },
    ])
    await user.click(screen.getByRole("button", { name: "Back" }))
    expect(close).toHaveBeenCalledOnce()
  })

  it("reviews independent consent through the admin transport without fetching memberships", async () => {
    data.consent.related_membership_id = null
    permissions.push("volunteers.consents.read_all")
    const user = userEvent.setup()
    renderReview("consent", "admin")
    await ready()
    expect(memberReads).toBe(0)
    expect(
      screen.queryByRole("heading", { name: "Membership decision" })
    ).not.toBeInTheDocument()
    await user.click(screen.getByRole("button", { name: /Verify consent/i }))
    await user.click(
      within(screen.getByRole("alertdialog")).getByRole("button", {
        name: /Verify consent/i,
      })
    )
    await waitFor(() => expect(writes).toHaveLength(1))
    expect(writes[0].path).toBe(
      "/api/v1/admin/volunteer-consents/consent/verify"
    )
  })

  it("does not invent membership access for a consent-only reader", async () => {
    permissions = ["volunteers.consents.read_scoped"]
    data.consent.can_review = false
    renderReview("consent")
    await ready()
    expect(memberReads).toBe(0)
    expect(
      screen.queryByRole("button", { name: /Verify consent/i })
    ).not.toBeInTheDocument()
    expect(
      screen.queryByRole("button", { name: "Accept membership" })
    ).not.toBeInTheDocument()
    expect(screen.getByText("This consent review is read-only.")).toBeVisible()
    expect(
      screen.queryByRole("link", { name: "View membership" })
    ).not.toBeInTheDocument()
  })

  it("preserves the exact consent from a deep link when membership has a newer document", async () => {
    data.member.consent = {
      ...data.consent,
      id: "newer-consent",
      guardian_name: "Another guardian",
    }
    renderReview("consent")
    await ready()
    expect(screen.getByText("Sonam Wangmo")).toBeVisible()
    expect(screen.queryByText("Another guardian")).not.toBeInTheDocument()
  })

  it("retains a rich reason after a stale membership decision and retries explicitly", async () => {
    failDecision = true
    const user = userEvent.setup()
    renderReview()
    await ready()
    await user.click(screen.getByRole("button", { name: "Other actions" }))
    await user.click(
      await screen.findByRole("menuitem", { name: "Request changes" })
    )
    const dialog = screen.getByRole("alertdialog")
    const editor = within(dialog).getByRole("textbox", { name: /Reason/ })
    await user.type(editor, "Please correct your education details.")
    await user.click(
      within(dialog).getByRole("button", { name: "Send requested changes" })
    )
    expect(await within(dialog).findByRole("alert")).toHaveTextContent(
      "This request changed"
    )
    expect(editor).toHaveTextContent("Please correct your education details.")
    failDecision = false
    await user.click(
      within(dialog).getByRole("button", { name: "Send requested changes" })
    )
    await waitFor(() =>
      expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument()
    )
    expect(writes).toHaveLength(2)
    expect(writes[1].body).toEqual(writes[0].body)
  })

  it("opens rejection from other actions and still requires a reason before submitting", async () => {
    const user = userEvent.setup()
    renderReview()
    await ready()
    await user.click(screen.getByRole("button", { name: "Other actions" }))
    await user.click(
      await screen.findByRole("menuitem", { name: "Reject membership" })
    )
    const dialog = screen.getByRole("alertdialog")
    await user.click(
      within(dialog).getByRole("button", {
        name: "Reject membership",
      })
    )
    expect(within(dialog).getByRole("alert")).toHaveTextContent(
      "Enter a reason"
    )
    expect(writes).toHaveLength(0)
    await user.type(
      within(dialog).getByRole("textbox", { name: /Reason/ }),
      "This membership cannot be confirmed."
    )
    await user.click(
      within(dialog).getByRole("button", {
        name: "Reject membership",
      })
    )
    await waitFor(() =>
      expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument()
    )
    expect(writes).toHaveLength(1)
    expect(writes[0].path).toBe(
      "/api/v1/coordinator/organization-memberships/membership/reject"
    )
    expect(writes[0].body).toMatchObject({ version: 3 })
    expect(JSON.stringify(writes[0].body)).toContain(
      "This membership cannot be confirmed."
    )
    expect(
      screen.queryByRole("button", { name: "Other actions" })
    ).not.toBeInTheDocument()
  })

  it("hides cached applicant data when membership access is revoked", async () => {
    const { queryClient } = renderReview()
    await ready()
    membershipError = 404
    await act(async () => {
      await queryClient.invalidateQueries({
        queryKey: ["management", "memberships"],
      })
    })
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Membership access changed"
    )
    expect(screen.queryByText("Sonam Wangmo")).not.toBeInTheDocument()
    expect(
      screen.queryByRole("button", { name: "Accept membership" })
    ).not.toBeInTheDocument()
  })

  it("retries a failed consent deep link without a premature membership request", async () => {
    consentError = 403
    const user = userEvent.setup()
    renderReview("consent")
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Consent access changed"
    )
    expect(memberReads).toBe(0)
    consentError = 0
    await user.click(screen.getByRole("button", { name: "Retry" }))
    await ready()
    expect(memberReads).toBe(0)
  })

  it("keeps a required missing consent visible without granting review controls", async () => {
    data.member.consent = null
    renderReview()
    await ready()
    expect(screen.getByText("Outstanding")).toBeVisible()
    expect(
      screen.queryByRole("link", { name: "View consent" })
    ).not.toBeInTheDocument()
    expect(
      screen.queryByRole("button", { name: /Verify consent/i })
    ).not.toBeInTheDocument()
    expect(
      screen.getByRole("button", { name: "Accept membership" })
    ).toBeEnabled()
  })

  it("hides cached consent and its membership link after access is revoked", async () => {
    const { queryClient } = renderReview("consent")
    await ready()
    consentError = 403
    await act(async () => {
      await queryClient.invalidateQueries({
        queryKey: ["management", "volunteer-consents"],
      })
    })
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Consent access changed"
    )
    expect(screen.queryByText("Sonam Wangmo")).not.toBeInTheDocument()
    expect(
      screen.queryByRole("link", { name: "View membership" })
    ).not.toBeInTheDocument()
  })

  it("refreshes the preview link when consent changes without offering consent decisions", async () => {
    const { queryClient } = renderReview()
    await ready()
    data.member.consent = {
      ...data.consent,
      id: "replacement",
      guardian_name: "Replacement guardian",
    }
    await act(async () => {
      await queryClient.invalidateQueries({
        queryKey: ["management", "memberships"],
      })
    })
    expect(await screen.findByText("Replacement guardian")).toBeVisible()
    expect(screen.getByRole("link", { name: "View consent" })).toHaveAttribute(
      "href",
      "/dashboard/volunteer-consents/replacement"
    )
    expect(
      screen.queryByRole("button", { name: /Verify consent/i })
    ).not.toBeInTheDocument()
    expect(writes).toHaveLength(0)
  })

  it("prevents self review even when the consent projection allows review", async () => {
    reviewerId = "volunteer"
    data.member.can_review = false
    renderReview("consent")
    await ready()
    expect(
      screen.queryByRole("button", { name: /Verify consent/i })
    ).not.toBeInTheDocument()
    expect(
      screen.queryByRole("button", { name: "Accept membership" })
    ).not.toBeInTheDocument()
    expect(
      screen.getByText("Another reviewer must review your own consent.")
    ).toBeVisible()
  })
  it("loads the authorized document preview beside the consent details", async () => {
    renderReview("consent")
    const preview = await screen.findByTitle("Consent form preview")
    expect(preview).toHaveAttribute(
      "src",
      "https://storage.vmis.test/consent.pdf#view=FitH&navpanes=0"
    )
    expect(preview).toHaveAttribute("referrerpolicy", "no-referrer")
    expect(
      screen.getByRole("link", { name: "Open in new tab" })
    ).toHaveAttribute("rel", "noopener noreferrer")
    expect(previewReads).toBe(1)
  })

  it("shows a recoverable preview error while leaving consent decisions available", async () => {
    previewError = 403
    const user = userEvent.setup()
    renderReview("consent")
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Preview access changed"
    )
    expect(
      screen.getByRole("button", { name: /Verify consent/i })
    ).toBeEnabled()
    expect(screen.queryByTitle("Consent form preview")).not.toBeInTheDocument()
    previewError = 0
    await user.click(screen.getByRole("button", { name: "Try again" }))
    expect(await screen.findByTitle("Consent form preview")).toBeVisible()
    expect(previewReads).toBe(2)
  })
  it("keeps the full profile and histories collapsed until explicitly opened", async () => {
    const user = userEvent.setup()
    renderReview()
    await ready()
    const history = screen.getByRole("button", { name: "Membership history" })
    expect(history).toHaveAttribute("aria-expanded", "false")
    expect(screen.queryByRole("list")).not.toBeInTheDocument()
    await user.click(history)
    expect(history).toHaveAttribute("aria-expanded", "true")
    expect(
      within(screen.getByRole("list")).getByText("Submitted")
    ).toBeVisible()
    const profile = screen.getByRole("button", {
      name: "View full applicant profile",
    })
    expect(profile).toHaveAttribute("aria-expanded", "false")
    await user.click(profile)
    expect(screen.getByText("Date of birth")).toBeVisible()
    expect(
      screen.getAllByText("karma@example.test", { exact: true })
    ).toHaveLength(1)
  })

  it("uses the exact scoped avatar endpoint and falls back when photo access is denied", async () => {
    data.member.avatar_file_id = "photo"
    const received = vi.fn()
    server.use(
      http.get(
        `${origin}/coordinator/organization-memberships/membership/avatar-url`,
        ({ request }) => {
          received(request.headers.get("authorization"))
          return HttpResponse.json(
            { detail: "Avatar access changed" },
            { status: 403 }
          )
        }
      )
    )
    renderReview()
    await ready()
    await waitFor(() =>
      expect(received).toHaveBeenCalledWith("Bearer synthetic-review-token")
    )
    expect(screen.getByLabelText("Karma Wangmo's initials")).toBeVisible()
  })
})
