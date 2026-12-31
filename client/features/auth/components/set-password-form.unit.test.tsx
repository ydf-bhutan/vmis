import { render, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { apiRequest } from "@/lib/api/http"
import { SetPasswordForm } from "./set-password-form"

vi.mock("@/lib/api/http", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api/http")>()),
  apiRequest: vi.fn(),
}))
vi.mock("./turnstile", () => ({
  useTurnstile: () => ({
    ready: true,
    getToken: async () => undefined,
    renew: () => undefined,
    widget: null,
  }),
}))
const request = vi.mocked(apiRequest)
const token = "synthetic-account-token-at-least-32-characters"

beforeEach(() => {
  request.mockReset()
})

async function fillPasswords(password: string, confirmation = password) {
  const user = userEvent.setup()
  await user.type(screen.getByLabelText("New password"), password)
  await user.type(screen.getByLabelText("Confirm password"), confirmation)
  return user
}

describe("SetPasswordForm", () => {
  it("requires an email token", () => {
    render(<SetPasswordForm />)
    expect(
      screen.queryByRole("button", { name: "Save password" })
    ).not.toBeInTheDocument()
    expect(screen.getByRole("status")).toHaveTextContent(
      "Open the invitation or recovery link"
    )
    expect(request).not.toHaveBeenCalled()
  })

  it("removes the token from browser history while preserving other URL parts", () => {
    window.history.replaceState(
      null,
      "",
      `/set-password?token=${token}&source=email#form`
    )
    render(<SetPasswordForm />)
    expect(window.location.search).toBe("?source=email")
    expect(window.location.hash).toBe("#form")
    expect(screen.getByRole("button", { name: "Save password" })).toBeEnabled()
  })

  it("rejects mismatched passwords without calling the API", async () => {
    window.history.replaceState(null, "", `/set-password?token=${token}`)
    render(<SetPasswordForm />)
    const user = await fillPasswords("long-test-password", "different-password")
    await user.click(screen.getByRole("button", { name: "Save password" }))
    expect(screen.getByRole("alert")).toHaveTextContent("Passwords must match.")
    expect(request).not.toHaveBeenCalled()
  })

  it("submits the captured token and replaces the form after success", async () => {
    request.mockResolvedValue({ success: true, data: null })
    window.history.replaceState(null, "", `/set-password?token=${token}`)
    render(<SetPasswordForm />)
    const user = await fillPasswords(" long-test-password ")
    await user.click(screen.getByRole("button", { name: "Save password" }))
    expect(request).toHaveBeenCalledWith("/api/v1/auth/set-password", {
      method: "POST",
      credentials: "omit",
      headers: undefined,
      body: JSON.stringify({ token, password: " long-test-password " }),
    })
    expect(await screen.findByRole("status")).toHaveTextContent(
      "Your password has been saved"
    )
    expect(screen.queryByLabelText("New password")).not.toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Sign in" })).toHaveAttribute(
      "href",
      "/login"
    )
  })

  it("retains values and permits retry after an API failure", async () => {
    request.mockRejectedValueOnce(new Error("Invalid or expired account token"))
    request.mockResolvedValueOnce({ success: true, data: null })
    window.history.replaceState(null, "", `/set-password?token=${token}`)
    render(<SetPasswordForm />)
    const user = await fillPasswords("long-test-password")
    await user.click(screen.getByRole("button", { name: "Save password" }))
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Invalid or expired account token"
    )
    expect(screen.getByLabelText("New password")).toHaveValue(
      "long-test-password"
    )
    await user.click(screen.getByRole("button", { name: "Save password" }))
    await waitFor(() => expect(request).toHaveBeenCalledTimes(2))
    expect(await screen.findByRole("status")).toHaveTextContent(
      "Your password has been saved"
    )
  })
})
