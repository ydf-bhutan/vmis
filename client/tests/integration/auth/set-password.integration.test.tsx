import { screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { describe, expect, it } from "vitest"
import { SetPasswordForm } from "@/features/auth/components/set-password-form"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"
import { apiOrigin } from "./fixtures"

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

  it("renders an invalid account-link error and preserves entered passwords", async () => {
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
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Invalid or expired account token"
    )
    expect(screen.getByLabelText("New password")).toHaveValue(
      "synthetic-password"
    )
    expect(screen.getByRole("button", { name: "Save password" })).toBeEnabled()
  })
})
