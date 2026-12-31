import { screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { beforeEach, expect, it, vi } from "vitest"
import { LoginForm } from "@/features/auth/components/login-form"
import {
  clearAccessToken,
  setAccessToken,
} from "@/features/auth/lib/access-token"
import { OnboardingSettingsPage } from "@/features/onboarding-settings/pages/onboarding-settings-page"
import { SignupGate } from "@/features/registration/components/signup-gate"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}))
const origin = "https://api.vmis.test/api/v1"
function options(open: boolean) {
  server.use(
    http.get(`${origin}/onboarding/options`, () =>
      HttpResponse.json({ data: { allow_public_registration: open } })
    )
  )
}
beforeEach(() => clearAccessToken())

it("replaces the sign-up form with a notice while sign-ups are closed", async () => {
  options(false)
  renderWithProviders(<SignupGate kind="cluster">Form</SignupGate>)
  expect(
    await screen.findByRole("heading", { name: "Sign-ups are closed" })
  ).toBeVisible()
  expect(screen.queryByText("Form")).not.toBeInTheDocument()
  expect(screen.getByText("Log in").closest("a")).toHaveAttribute(
    "href",
    "/login?application=cluster"
  )
})

it("keeps an open form in place if the setting changes", async () => {
  options(true)
  const { queryClient } = renderWithProviders(<SignupGate>Form</SignupGate>)
  expect(await screen.findByText("Form")).toBeVisible()
  options(false)
  await queryClient.refetchQueries({ queryKey: ["registration"] })
  expect(screen.getByText("Form")).toBeVisible()
})

it("shows the form when the setting cannot be loaded", async () => {
  server.use(
    http.get(`${origin}/onboarding/options`, () =>
      HttpResponse.json({ detail: "Unavailable" }, { status: 503 })
    )
  )
  renderWithProviders(<SignupGate>Form</SignupGate>)
  expect(await screen.findByText("Form")).toBeVisible()
})

it("hides the login page's sign-up link while sign-ups are closed", async () => {
  options(false)
  renderWithProviders(<LoginForm />)
  await waitFor(() =>
    expect(screen.queryByText("Sign up")).not.toBeInTheDocument()
  )
  expect(screen.getByRole("button", { name: "Login" })).toBeVisible()
})

it("saves the switch from onboarding settings", async () => {
  setAccessToken("synthetic-access")
  const policy = {
    version: 3,
    review_destination: "ADMIN",
    membership_requires_verification: true,
    consent_policy: "ALL",
    consent_age_threshold: 18,
    allow_manual_coordinator_assignment: false,
    allow_public_registration: true,
    allow_independent_volunteers: false,
    require_verified_email_for_applications: true,
    area_can_review_organizations: false,
    consent_fallback: "ADMIN",
  }
  const bodies: unknown[] = []
  server.use(
    http.get(`${origin}/auth/me`, () =>
      HttpResponse.json({
        data: {
          id: "admin",
          permissions: [
            "onboarding.settings.read",
            "onboarding.settings.update",
          ],
        },
      })
    ),
    http.get(`${origin}/admin/onboarding-settings`, () =>
      HttpResponse.json({ data: policy })
    ),
    http.put(`${origin}/admin/onboarding-settings`, async ({ request }) => {
      const body = (await request.json()) as object
      bodies.push(body)
      return HttpResponse.json({ data: { ...body, version: 4 } })
    })
  )
  const user = userEvent.setup()
  renderWithProviders(<OnboardingSettingsPage />)
  await user.click(
    await screen.findByRole("switch", { name: "Allow new sign-ups" })
  )
  await user.click(screen.getByRole("button", { name: "Save settings" }))
  await waitFor(() =>
    expect(bodies).toEqual([{ ...policy, allow_public_registration: false }])
  )
})

it("does not let view-only staff change onboarding settings", async () => {
  setAccessToken("synthetic-access")
  server.use(
    http.get(`${origin}/auth/me`, () =>
      HttpResponse.json({
        data: { id: "viewer", permissions: ["onboarding.settings.read"] },
      })
    ),
    http.get(`${origin}/admin/onboarding-settings`, () =>
      HttpResponse.json({
        data: {
          version: 3,
          review_destination: "ADMIN",
          membership_requires_verification: true,
          consent_policy: "ALL",
          consent_age_threshold: 18,
          allow_manual_coordinator_assignment: false,
          allow_public_registration: true,
          allow_independent_volunteers: false,
          require_verified_email_for_applications: true,
          area_can_review_organizations: false,
          consent_fallback: "ADMIN",
        },
      })
    )
  )
  const user = userEvent.setup()
  renderWithProviders(<OnboardingSettingsPage />)
  const signUps = await screen.findByRole("switch", {
    name: "Allow new sign-ups",
  })
  expect(screen.getByText(/view-only access/)).toBeVisible()
  await user.click(signUps)
  expect(signUps).toBeChecked()
  await user.click(screen.getByRole("radio", { name: "Not required" }))
  expect(screen.getByRole("radio", { name: "Everyone" })).toBeChecked()
  expect(screen.queryByRole("button", { name: "Save settings" })).toBeNull()
})
