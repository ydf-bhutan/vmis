import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { PortfolioReviewSettingsPage } from "@/features/portfolio-records/pages/review-settings-page"
import { PortfolioSubmissionPage } from "@/features/portfolio-records/pages/submission-page"
import { ProfileRecords } from "@/features/portfolio-records/components/profile-records"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"

const navigation = vi.hoisted(() => ({ push: vi.fn() }))
vi.mock("next/navigation", () => ({ useRouter: () => navigation }))
const origin = "https://api.vmis.test/api/v1",
  endpoint = `${origin}/admin/portfolio-review-settings`
const user = {
  id: "admin",
  username: "admin",
  email: "admin@example.com",
  status: "ACTIVE",
  permissions: [
    "portfolio_records.settings.read",
    "portfolio_records.settings.update",
    "profile.read",
    "portfolio_records.manage_own",
    "profile.update",
    "files.upload",
  ],
}
const policies = ["SKILL", "ACHIEVEMENT"].map((kind) => ({
  kind,
  verification_required: true,
  review_destination: "COORDINATOR",
  version: 1,
  updated_at: "2026-01-01T00:00:00Z",
}))
beforeEach(() => {
  vi.clearAllMocks()
  setAccessToken("synthetic-policy-token")
  server.use(
    http.get(`${origin}/auth/me`, () => HttpResponse.json({ data: user })),
    http.get(endpoint, () => HttpResponse.json({ data: { policies } }))
  )
})

describe("skills and achievement verification settings", () => {
  it("saves independent requirements and reviewer choices without exposing metadata in the update", async () => {
    let payload: unknown
    server.use(
      http.put(endpoint, async ({ request }) => {
        payload = await request.json()
        return HttpResponse.json({
          data: {
            policies: (payload as { policies: typeof policies }).policies.map(
              (p) => ({ ...p, version: 2, updated_at: "2026-02-01T00:00:00Z" })
            ),
          },
        })
      })
    )
    renderWithProviders(<PortfolioReviewSettingsPage />)
    const skills = await screen.findByRole("region", { name: "Skills" }),
      achievements = screen.getByRole("region", { name: "Achievements" })
    expect(screen.getByRole("button", { name: "Save settings" })).toBeDisabled()
    await userEvent.click(
      within(skills).getByRole("switch", { name: "Require verification" })
    )
    expect(within(skills).queryByRole("combobox")).not.toBeInTheDocument()
    expect(within(skills).getByText(/marked as not reviewed/)).toBeVisible()
    await userEvent.click(
      within(achievements).getByRole("combobox", { name: /Send verification/ })
    )
    await userEvent.click(
      await screen.findByRole("option", { name: "Administrator" })
    )
    await userEvent.click(screen.getByRole("button", { name: "Save settings" }))
    await waitFor(() => expect(payload).toBeDefined())
    expect(payload).toEqual({
      policies: [
        {
          kind: "SKILL",
          verification_required: false,
          review_destination: "COORDINATOR",
          version: 1,
        },
        {
          kind: "ACHIEVEMENT",
          verification_required: true,
          review_destination: "ADMIN",
          version: 1,
        },
      ],
    })
    await waitFor(() =>
      expect(
        screen.getByRole("button", { name: "Save settings" })
      ).toBeDisabled()
    )
  })
  it("preserves unsaved choices after a stale edit and confirms explicit reload", async () => {
    let reads = 0
    server.use(
      http.get(endpoint, () => {
        reads++
        return HttpResponse.json({
          data: {
            policies: policies.map((p) => ({
              ...p,
              version: reads > 1 ? 2 : 1,
            })),
          },
        })
      }),
      http.put(endpoint, () =>
        HttpResponse.json(
          {
            detail:
              "Verification settings changed. Reload the latest settings before saving.",
          },
          { status: 409 }
        )
      )
    )
    renderWithProviders(<PortfolioReviewSettingsPage />)
    const skills = await screen.findByRole("region", { name: "Skills" })
    await userEvent.click(within(skills).getByRole("switch"))
    await userEvent.click(screen.getByRole("button", { name: "Save settings" }))
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Verification settings changed"
    )
    expect(within(skills).getByRole("switch")).not.toBeChecked()
    await userEvent.click(
      screen.getByRole("button", { name: "Reload latest settings" })
    )
    const dialog = await screen.findByRole("alertdialog")
    await userEvent.click(
      within(dialog).getByRole("button", {
        name: "Reload settings",
      })
    )
    await waitFor(() =>
      expect(
        within(screen.getByRole("region", { name: "Skills" })).getByRole(
          "switch"
        )
      ).toBeChecked()
    )
  })
  it("allows read-only policy access while disabling all edits", async () => {
    server.use(
      http.get(`${origin}/auth/me`, () =>
        HttpResponse.json({
          data: { ...user, permissions: ["portfolio_records.settings.read"] },
        })
      )
    )
    renderWithProviders(<PortfolioReviewSettingsPage />)
    expect(await screen.findByText(/view-only access/)).toBeVisible()
    for (const toggle of screen.getAllByRole("switch"))
      expect(toggle).toHaveAttribute("aria-disabled", "true")
    expect(
      screen.queryByRole("button", { name: "Save settings" })
    ).not.toBeInTheDocument()
  })
  it("shows immediate publication guidance and never labels unreviewed entries as verified", async () => {
    server.use(
      http.get(`${origin}/me/portfolio-records/policy`, () =>
        HttpResponse.json({
          data: {
            policies: policies.map((p) => ({
              ...p,
              verification_required: false,
            })),
          },
        })
      )
    )
    renderWithProviders(<PortfolioSubmissionPage kind="SKILL" />)
    expect(
      await screen.findByText(/Verification is not required/)
    ).toBeVisible()
    expect(
      await screen.findByRole("button", { name: "Add to profile" })
    ).toBeEnabled()
    expect(
      screen.queryByRole("button", { name: "Submit for review" })
    ).not.toBeInTheDocument()
    renderWithProviders(
      <ProfileRecords
        records={[
          {
            id: "skill",
            kind: "SKILL",
            title: "First aid",
            issuer: null,
            category_name: null,
            achieved_on: null,
            is_verified: false,
          },
        ]}
      />
    )
    expect(screen.getByText(/Not reviewed/)).toBeVisible()
    expect(screen.queryByLabelText("Verified")).not.toBeInTheDocument()
  })

  it("shows the saved achievement details in the profile", () => {
    renderWithProviders(
      <ProfileRecords
        records={[
          {
            id: "achievement",
            kind: "ACHIEVEMENT",
            title: "Youth leadership award",
            issuer: "Test Academy",
            category_name: "Leadership",
            achieved_on: "2025-01-12",
            description: "Completed assessed training",
            is_verified: true,
          },
        ]}
      />
    )
    expect(
      screen.getByRole("heading", { name: "Youth leadership award" })
    ).toBeVisible()
    for (const detail of [
      "Verified",
      "Leadership",
      "Test Academy",
      "12 Jan 2025",
      "Completed assessed training",
    ]) {
      expect(screen.getByText(detail)).toBeVisible()
    }
  })
})
