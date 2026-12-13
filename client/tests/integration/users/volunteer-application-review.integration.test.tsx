import { screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { expect, it, vi } from "vitest"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { VolunteerApplicationsPage } from "@/features/volunteers/pages/volunteer-applications-page"
import { server } from "@/tests/mocks/server"
import { renderWithProviders } from "@/tests/render"

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn() }),
}))

const api = "https://api.vmis.test/api/v1"
const id = "00000000-0000-4000-8000-000000000001"
const detail = {
  id,
  user_id: "candidate",
  name: "Pema Dorji",
  email: "candidate@example.test",
  status: "PENDING",
  account_role: "USER",
  submitted_at: "2026-12-12T04:30:00Z",
  profile_updated_at: "2026-12-12T04:29:03.123456Z",
  eligibility: {
    profile_complete: true,
    account_active: true,
    email_verified: true,
    consent_required: true,
    consent_status: "PENDING",
    organization_membership_status: "ACTIVE",
  },
}

it("confirms volunteer approval with the profile version that was reviewed", async () => {
  setAccessToken("reviewer-access")
  const decide = vi.fn()
  const url = `${api}/admin/volunteer-applications/${id}`
  server.use(
    http.get(`${api}/auth/me`, () =>
      HttpResponse.json({
        data: {
          id: "reviewer",
          permissions: ["volunteers.applications_review"],
        },
      })
    ),
    http.get(url, () => HttpResponse.json({ data: detail })),
    http.post(`${url}/decision`, async ({ request }) => {
      decide(await request.json())
      return HttpResponse.json({
        data: { ...detail, status: "APPROVED", account_role: "VOLUNTEER" },
      })
    })
  )
  const user = userEvent.setup()
  renderWithProviders(<VolunteerApplicationsPage id={id} />)
  await screen.findByText("Pema Dorji")
  await user.click(screen.getByRole("button", { name: "Approve application" }))
  const confirmation = await screen.findByRole("alertdialog")
  await user.click(
    within(confirmation).getByRole("button", { name: "Approve application" })
  )
  expect(await screen.findByText("Approved")).toBeVisible()
  expect(decide).toHaveBeenCalledExactlyOnceWith({
    status: "APPROVED",
    expected_profile_updated_at: detail.profile_updated_at,
    comment: "",
  })
})
