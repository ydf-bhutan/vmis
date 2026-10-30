import { screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { describe, expect, it, vi } from "vitest"
import { AccountRegistrationForm } from "@/features/registration/components/account-registration-form"
import { getAccessToken } from "@/features/auth/lib/access-token"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"

const navigation = vi.hoisted(() => ({ replace: vi.fn() }))
vi.mock("next/navigation", () => ({ useRouter: () => navigation }))
const origin = "https://api.vmis.test"
async function enterAccount() {
  const user = userEvent.setup()
  await user.type(screen.getByLabelText("First name", { exact: false }), "Test")
  await user.type(
    screen.getByLabelText("Email address", { exact: false }),
    "new@example.test"
  )
  await user.type(
    screen.getByLabelText("Password", {
      exact: false,
      selector: "input[id='password']",
    }),
    "long-synthetic-password"
  )
  await user.type(
    screen.getByLabelText("Confirm password", {
      exact: false,
      selector: "input",
    }),
    "long-synthetic-password"
  )
  await user.click(screen.getByRole("button", { name: "Create account" }))
  return user
}
describe("account registration", () => {
  it("creates a new account, automatically requests OTP and opens the dashboard after verification", async () => {
    let verified = false
    const registered = vi.fn()
    const codes = vi.fn()
    const identity = {
      id: "new-user",
      email: "new@example.test",
      username: "vmis_generated",
      permissions: [],
    }
    server.use(
      http.post(`${origin}/api/v1/volunteers/register`, async ({ request }) => {
        const body = await request.json()
        expect(body).toEqual({
          email: identity.email,
          password: "long-synthetic-password",
          first_name: "Test",
          middle_name: null,
          last_name: null,
        })
        registered()
        return HttpResponse.json({ data: identity }, { status: 201 })
      }),
      http.post(`${origin}/api/v1/auth/login`, () =>
        verified
          ? HttpResponse.json({ data: { access_token: "verified-access" } })
          : HttpResponse.json(
              {
                detail: {
                  code: "EMAIL_VERIFICATION_REQUIRED",
                  message: "Verify email",
                },
              },
              { status: 403 }
            )
      ),
      http.post(`${origin}/api/v1/auth/email-verification/session`, () =>
        HttpResponse.json({
          data: {
            user_id: identity.id,
            email: identity.email,
            verification_token: "limited",
          },
        })
      ),
      http.post(
        `${origin}/api/v1/auth/email-verification/request`,
        ({ request }) => {
          expect(request.headers.get("authorization")).toBe("Bearer limited")
          codes()
          return HttpResponse.json({
            data: {
              verification_id: "challenge",
              email_verified: false,
              expires_at: new Date(Date.now() + 600000).toISOString(),
              resend_available_at: new Date(Date.now() + 60000).toISOString(),
            },
          })
        }
      ),
      http.post(
        `${origin}/api/v1/auth/email-verification/confirm`,
        async ({ request }) => {
          expect(await request.json()).toEqual({
            verification_id: "challenge",
            code: "001234",
          })
          verified = true
          return HttpResponse.json({ data: { email_verified: true } })
        }
      ),
      http.get(`${origin}/api/v1/auth/me`, () => {
        expect(verified).toBe(true)
        return HttpResponse.json({ data: identity })
      }),
      http.get(`${origin}/api/v1/me/account`, () =>
        HttpResponse.json({
          data: {
            account: identity,
            profile: { first_name: "Test" },
            email_verified_at: new Date().toISOString(),
          },
        })
      )
    )
    const { queryClient } = renderWithProviders(<AccountRegistrationForm />)
    expect(screen.queryByRole("tab")).not.toBeInTheDocument()
    expect(
      screen.queryByLabelText("Date of birth", { exact: false })
    ).not.toBeInTheDocument()
    const user = await enterAccount()
    await user.type(await screen.findByLabelText("Verification code"), "001234")
    expect(registered).toHaveBeenCalledOnce()
    expect(codes).toHaveBeenCalledOnce()
    expect(getAccessToken()).toBeNull()
    expect(navigation.replace).not.toHaveBeenCalled()
    await user.click(screen.getByRole("button", { name: "Verify email" }))
    await waitFor(() =>
      expect(navigation.replace).toHaveBeenCalledWith("/dashboard")
    )
    expect(getAccessToken()).toBe("verified-access")
    expect(localStorage.length + sessionStorage.length).toBe(0)
    queryClient.clear()
  })

  it("keeps duplicate-account rejection on signup and provides a separate sign-in link", async () => {
    server.use(
      http.post(`${origin}/api/v1/volunteers/register`, () =>
        HttpResponse.json(
          { detail: "Email already registered. Sign in to continue." },
          { status: 409 }
        )
      )
    )
    const { queryClient } = renderWithProviders(<AccountRegistrationForm />)
    await enterAccount()
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Email already registered"
    )
    expect(screen.getByRole("link", { name: "Sign in" })).toHaveAttribute(
      "href",
      "/login"
    )
    expect(getAccessToken()).toBeNull()
    expect(navigation.replace).not.toHaveBeenCalled()
    queryClient.clear()
  })
})
