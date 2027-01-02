import { screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { describe, expect, it, vi } from "vitest"
import { SetPasswordForm } from "@/features/auth/components/set-password-form"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"
import { apiOrigin } from "./fixtures"

vi.mock("@/features/auth/components/turnstile", () => ({
  useTurnstile: () => ({
    ready: true,
    getToken: async () => undefined,
    renew: () => undefined,
    widget: null,
  }),
}))

describe("account-link form and HTTP transport", () => {
  it("scrubs the URL token and sends it only in the password request body", async () => {
    const token = "synthetic-account-link-token-123456789"
    window.history.replaceState(
      null,
      "",
      `/set-password?token=${token}&source=email#form`
    )
    let body: unknown
    let url: string | undefined
    server.use(
      http.post(
        `${apiOrigin}/api/v1/auth/set-password`,
        async ({ request }) => {
          body = await request.json()
          url = request.url
          return HttpResponse.json({
            success: true,
            message: "Password set successfully",
            data: null,
          })
        }
      )
    )
    const user = userEvent.setup()
    renderWithProviders(<SetPasswordForm />)
    expect(window.location.search).toBe("?source=email")
    expect(window.location.hash).toBe("#form")
    await user.type(
      screen.getByLabelText("New password"),
      " synthetic password "
    )
    await user.type(
      screen.getByLabelText("Confirm password"),
      " synthetic password "
    )
    await user.click(screen.getByRole("button", { name: "Save password" }))
    expect(await screen.findByRole("status")).toHaveTextContent(
      "Your password has been saved"
    )
    expect(body).toEqual({ token, password: " synthetic password " })
    expect(url).toBe(`${apiOrigin}/api/v1/auth/set-password`)
    expect(screen.getByRole("button", { name: "Sign in" })).toHaveAttribute(
      "href",
      "/login"
    )
    expect(screen.queryByLabelText("New password")).not.toBeInTheDocument()
  })

  it("offers a recovery link when the account link is invalid", async () => {
    window.history.replaceState(
      null,
      "",
      "/set-password?token=synthetic-invalid-account-token-123456"
    )
    server.use(
      http.post(`${apiOrigin}/api/v1/auth/set-password`, () =>
        HttpResponse.json(
          { detail: "Invalid or expired account token" },
          { status: 400 }
        )
      )
    )
    const user = userEvent.setup()
    renderWithProviders(<SetPasswordForm />)
    await user.type(screen.getByLabelText("New password"), "synthetic-password")
    await user.type(
      screen.getByLabelText("Confirm password"),
      "synthetic-password"
    )
    await user.click(screen.getByRole("button", { name: "Save password" }))
    expect(await screen.findByRole("status")).toHaveTextContent(
      "This link is invalid or has expired."
    )
    expect(screen.queryByLabelText("New password")).not.toBeInTheDocument()
    expect(
      screen.getByRole("button", { name: "Request a reset link" })
    ).toHaveAttribute("href", "/forgot-password")
  })
})
