import { screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { VerificationResumeGate } from "@/features/registration/components/verification-resume-gate"
import { getAccessToken } from "@/features/auth/lib/access-token"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"

const navigation = vi.hoisted(() => ({ replace: vi.fn() }))
vi.mock("next/navigation", () => ({ useRouter: () => navigation }))
const origin = "https://api.vmis.test/api/v1/auth"
const challenge = {
  verification_id: "existing-challenge",
  email_verified: false,
  expires_at: new Date(Date.now() + 600_000).toISOString(),
  resend_available_at: new Date(Date.now() + 40_000).toISOString(),
  delivery_status: "QUEUED",
}
beforeEach(() => navigation.replace.mockReset())

describe("verification after refresh", () => {
  it.each([
    { intent: "volunteer", destination: "/dashboard/profile" },
    {
      intent: "cluster",
      destination: "/dashboard/profile?application=cluster",
    },
    {
      intent: "dzongkhag",
      destination: "/dashboard/profile?application=dzongkhag",
    },
    { intent: "cluster", destination: "/dashboard", loginPage: true },
  ])(
    "restores $intent verification without resending and returns to its destination",
    async ({ intent, destination, loginPage }) => {
      server.use(
        http.post(`${origin}/email-verification/resume`, () =>
          HttpResponse.json({
            data: {
              user_id: "pending",
              email: "pending@example.com",
              verification_token: "limited",
              challenge,
              registration_intent: intent,
            },
          })
        ),
        http.post(
          `${origin}/email-verification/confirm`,
          async ({ request }) => {
            expect(request.headers.get("Authorization")).toBe("Bearer limited")
            expect(await request.json()).toEqual({
              verification_id: "existing-challenge",
              code: "001234",
            })
            return HttpResponse.json({ data: { email_verified: true } })
          }
        ),
        http.post(`${origin}/refresh`, () =>
          HttpResponse.json({ data: { access_token: "resumed-access" } })
        )
      )
      const user = userEvent.setup()
      renderWithProviders(
        <VerificationResumeGate loginPage={loginPage}>
          <p>Account form</p>
        </VerificationResumeGate>
      )
      const input = await screen.findByLabelText("Verification code")
      expect(input).toBeEnabled()
      expect(input).toHaveValue("")
      expect(screen.getByText("pending@example.com")).toBeVisible()
      expect(screen.queryByText("Account form")).not.toBeInTheDocument()
      expect(
        screen.getByRole("button", { name: /Resend code in/ })
      ).toBeDisabled()
      expect(getAccessToken()).toBeNull()
      expect(localStorage.length + sessionStorage.length).toBe(0)
      await user.type(input, "001234")
      await user.click(screen.getByRole("button", { name: "Verify email" }))
      await waitFor(() =>
        expect(navigation.replace).toHaveBeenCalledWith(destination)
      )
      expect(getAccessToken()).toBe("resumed-access")
      expect(localStorage.length + sessionStorage.length).toBe(0)
    }
  )

  it("shows the normal form when no verification is pending", async () => {
    server.use(
      http.post(`${origin}/email-verification/resume`, () =>
        HttpResponse.json({ data: null })
      )
    )
    renderWithProviders(
      <VerificationResumeGate>
        <p>Account form</p>
      </VerificationResumeGate>
    )
    expect(await screen.findByText("Account form")).toBeVisible()
  })

  it("offers login recovery for an expired credential and clears the pending cookie", async () => {
    const cancelled = vi.fn()
    server.use(
      http.post(`${origin}/email-verification/resume`, () =>
        HttpResponse.json(
          { detail: "Your verification session has expired. Log in again." },
          { status: 401 }
        )
      ),
      http.delete(`${origin}/email-verification/session`, () => {
        cancelled()
        return HttpResponse.json({ data: null })
      })
    )
    const user = userEvent.setup()
    renderWithProviders(
      <VerificationResumeGate loginPage>
        <p>Login form</p>
      </VerificationResumeGate>
    )
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "verification session has expired"
    )
    await user.click(screen.getByRole("button", { name: "Log in again" }))
    expect(await screen.findByText("Login form")).toBeVisible()
    expect(cancelled).toHaveBeenCalledOnce()
  })
})
