import { screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { describe, expect, it, vi } from "vitest"
import { LoginForm } from "@/features/auth/components/login-form"
import { getAccessToken } from "@/features/auth/lib/access-token"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"
import { apiOrigin, tokenResponse } from "./fixtures"

const navigation = vi.hoisted(() => ({ replace: vi.fn() }))
vi.mock("next/navigation", () => ({ useRouter: () => navigation }))

describe("unverified login", () => {
  it("stays outside the dashboard until the OTP is verified and full login succeeds", async () => {
    let verified = false
    let credentials: unknown
    server.use(
      http.post(`${apiOrigin}/api/v1/auth/login`, async ({ request }) => {
        credentials = await request.json()
        return verified
          ? HttpResponse.json(tokenResponse())
          : HttpResponse.json(
              {
                detail: {
                  code: "EMAIL_VERIFICATION_REQUIRED",
                  message: "Verify your email address before signing in.",
                },
              },
              { status: 403 }
            )
      }),
      http.post(`${apiOrigin}/api/v1/auth/refresh`, () => {
        expect(verified).toBe(true)
        return HttpResponse.json(tokenResponse())
      }),
      http.post(`${apiOrigin}/api/v1/auth/email-verification/session`, () =>
        HttpResponse.json({
          data: {
            user_id: "pending-user",
            email: "pending@example.com",
            verification_token: "verification-only-credential",
          },
        })
      ),
      http.post(
        `${apiOrigin}/api/v1/auth/email-verification/request`,
        ({ request }) => {
          expect(request.headers.get("Authorization")).toBe(
            "Bearer verification-only-credential"
          )
          return HttpResponse.json({
            data: {
              verification_id: "challenge-1",
              email_verified: false,
              expires_at: new Date(Date.now() + 600_000).toISOString(),
              resend_available_at: new Date(Date.now() + 60_000).toISOString(),
            },
          })
        }
      ),
      http.post(
        `${apiOrigin}/api/v1/auth/email-verification/confirm`,
        async ({ request }) => {
          expect(await request.json()).toEqual({
            verification_id: "challenge-1",
            code: "001234",
          })
          verified = true
          return HttpResponse.json({ data: { email_verified: true } })
        }
      )
    )
    const user = userEvent.setup()
    const { queryClient } = renderWithProviders(<LoginForm />)
    await user.type(screen.getByLabelText("Email"), "pending@example.com")
    await user.type(screen.getByLabelText("Password"), "private-password-123")
    await user.click(screen.getByRole("button", { name: "Login" }))
    await screen.findByRole("heading", { name: "Verify your email" })
    expect(getAccessToken()).toBeNull()
    expect(navigation.replace).not.toHaveBeenCalled()
    expect(localStorage.length).toBe(0)
    expect(sessionStorage.length).toBe(0)
    const codeInput = await screen.findByLabelText("Verification code")
    await waitFor(() => expect(codeInput).toBeEnabled())
    await user.type(codeInput, "001234")
    await user.click(screen.getByRole("button", { name: "Verify email" }))
    await waitFor(() =>
      expect(navigation.replace).toHaveBeenCalledWith("/dashboard/profile")
    )
    expect(credentials).toEqual({
      email: "pending@example.com",
      password: "private-password-123",
    })
    expect(getAccessToken()).toBe("synthetic-access-token")
    queryClient.clear()
  })
})
