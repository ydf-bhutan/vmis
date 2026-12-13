import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { ApiError } from "@/lib/api/http"
import { AuthGate } from "./auth-gate"

const { session, navigation } = vi.hoisted(() => ({
  session: {
    isPending: false,
    isError: false,
    error: null as Error | null,
    data: undefined as { id: string } | undefined,
    refetch: vi.fn(),
  },
  navigation: { replace: vi.fn() },
}))
vi.mock("@/features/users/hooks/use-current-user", () => ({
  useCurrentUser: () => session,
}))
vi.mock("next/navigation", () => ({ useRouter: () => navigation }))
beforeEach(() =>
  Object.assign(session, {
    isPending: false,
    isError: false,
    error: null,
    data: undefined,
  })
)

describe("AuthGate", () => {
  it("hides protected content while checking a session", () => {
    session.isPending = true
    render(<AuthGate>Private content</AuthGate>)
    expect(screen.getByRole("status")).toHaveTextContent(
      "Checking your session"
    )
    expect(screen.queryByText("Private content")).not.toBeInTheDocument()
  })

  it("renders children for a successful session", () => {
    render(<AuthGate>Private content</AuthGate>)
    expect(screen.getByText("Private content")).toBeInTheDocument()
    expect(navigation.replace).not.toHaveBeenCalled()
  })

  it("redirects an unauthorized session without exposing protected content", () => {
    Object.assign(session, {
      isError: true,
      error: new ApiError("Expired session", 401),
      data: { id: "old-account" },
    })
    render(<AuthGate>Private content</AuthGate>)
    expect(navigation.replace).toHaveBeenCalledWith("/login")
    expect(screen.queryByText("Private content")).not.toBeInTheDocument()
  })

  it("keeps an admitted form mounted through a transient session refetch failure", async () => {
    session.data = { id: "active-account" }
    const form = (
      <AuthGate>
        <input aria-label="Draft title" />
      </AuthGate>
    )
    const { rerender } = render(form)
    const field = screen.getByRole("textbox", { name: "Draft title" })
    await userEvent.setup().type(field, "Unsaved work")
    Object.assign(session, {
      isError: true,
      error: new ApiError("Unavailable", 503),
    })
    rerender(
      <AuthGate>
        <input aria-label="Draft title" />
      </AuthGate>
    )
    expect(field).toHaveFocus()
    expect(field).toHaveValue("Unsaved work")
  })

  it("offers retry for a service failure without redirecting", async () => {
    Object.assign(session, {
      isError: true,
      error: new ApiError("API unavailable", 503),
    })
    render(<AuthGate>Private content</AuthGate>)
    expect(screen.getByRole("alert")).toHaveTextContent("API unavailable")
    await userEvent
      .setup()
      .click(screen.getByRole("button", { name: "Try again" }))
    expect(session.refetch).toHaveBeenCalledOnce()
    expect(navigation.replace).not.toHaveBeenCalled()
    expect(screen.queryByText("Private content")).not.toBeInTheDocument()
  })
})
