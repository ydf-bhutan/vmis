import { renderWithProviders as render } from "@/tests/render"
import { screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { LoginForm } from "./login-form"

const { mutation, navigation } = vi.hoisted(() => ({
  mutation: {
    mutateAsync: vi.fn(),
    isPending: false,
    isError: false,
    error: null as Error | null,
  },
  navigation: { replace: vi.fn() },
}))
vi.mock("@/features/auth/hooks/use-login", () => ({ useLogin: () => mutation }))
vi.mock("next/navigation", () => ({ useRouter: () => navigation }))

beforeEach(() => {
  mutation.mutateAsync.mockReset().mockResolvedValue(undefined)
  Object.assign(mutation, { isPending: false, isError: false, error: null })
})

describe("LoginForm", () => {
  it.each([
    ["invalid", "secret", "Enter a valid email address."],
    ["person@example.com", "", "Enter your password."],
  ])(
    "rejects invalid credentials before requesting login (%s)",
    async (email, password, message) => {
      const user = userEvent.setup()
      render(<LoginForm />)
      await user.type(screen.getByLabelText("Email"), email)
      if (password) await user.type(screen.getByLabelText("Password"), password)
      await user.click(screen.getByRole("button", { name: "Login" }))
      expect(screen.getByRole("alert")).toHaveTextContent(message)
      expect(mutation.mutateAsync).not.toHaveBeenCalled()
      expect(navigation.replace).not.toHaveBeenCalled()
    }
  )

  it("preserves password whitespace and navigates only after successful login", async () => {
    const user = userEvent.setup()
    render(<LoginForm />)
    await user.type(screen.getByLabelText("Email"), " person@example.com ")
    await user.type(screen.getByLabelText("Password"), " secret password ")
    await user.click(screen.getByRole("button", { name: "Login" }))
    expect(mutation.mutateAsync).toHaveBeenCalledWith({
      email: "person@example.com",
      password: " secret password ",
      registrationIntent: "volunteer",
    })
    expect(navigation.replace).toHaveBeenCalledWith("/dashboard")
  })

  it("asks for the second factor before navigating", async () => {
    mutation.mutateAsync.mockResolvedValue({
      challengeToken: "synthetic-challenge",
    })
    const user = userEvent.setup()
    render(<LoginForm />)
    await user.type(screen.getByLabelText("Email"), "person@example.com")
    await user.type(screen.getByLabelText("Password"), "valid-password")
    await user.click(screen.getByRole("button", { name: "Login" }))
    expect(
      await screen.findByLabelText("Authenticator or recovery code")
    ).toBeVisible()
    expect(navigation.replace).not.toHaveBeenCalled()
    await user.click(screen.getByRole("button", { name: "Back to sign in" }))
    expect(screen.getByLabelText("Password")).toHaveValue("")
  })

  it("retains credentials and stays on the page after a rejected login", async () => {
    mutation.mutateAsync.mockRejectedValue(new Error("Invalid credentials"))
    const user = userEvent.setup()
    const view = render(<LoginForm />)
    await user.type(screen.getByLabelText("Email"), "person@example.com")
    await user.type(screen.getByLabelText("Password"), "wrong-password")
    await user.click(screen.getByRole("button", { name: "Login" }))
    Object.assign(mutation, {
      isError: true,
      error: new Error("Invalid credentials"),
    })
    view.rerender(<LoginForm />)
    expect(screen.getByRole("alert")).toHaveTextContent("Invalid credentials")
    expect(screen.getByLabelText("Email")).toHaveValue("person@example.com")
    expect(screen.getByLabelText("Password")).toHaveValue("wrong-password")
    expect(navigation.replace).not.toHaveBeenCalled()
  })

  it("disables credential controls during login", () => {
    mutation.isPending = true
    render(<LoginForm />)
    expect(screen.getByLabelText("Email")).toBeDisabled()
    expect(screen.getByLabelText("Password")).toBeDisabled()
    expect(screen.getByRole("button", { name: "Signing in..." })).toBeDisabled()
    expect(screen.getByRole("button", { name: "Show password" })).toBeDisabled()
  })

  it("toggles password visibility without submitting", async () => {
    const user = userEvent.setup()
    render(<LoginForm />)
    await user.click(screen.getByRole("button", { name: "Show password" }))
    expect(screen.getByLabelText("Password")).toHaveAttribute("type", "text")
    expect(
      screen.getByRole("button", { name: "Hide password" })
    ).toHaveAttribute("aria-pressed", "true")
    await user.click(screen.getByRole("button", { name: "Hide password" }))
    expect(screen.getByLabelText("Password")).toHaveAttribute(
      "type",
      "password"
    )
    expect(mutation.mutateAsync).not.toHaveBeenCalled()
  })
})
