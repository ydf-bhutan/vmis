import { render, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { ApiError } from "@/lib/api/http"
import { GuestGate } from "./guest-gate"

const { queryClient, navigation } = vi.hoisted(() => ({
  queryClient: { fetchQuery: vi.fn() },
  navigation: { replace: vi.fn() },
}))
vi.mock("@tanstack/react-query", () => ({ useQueryClient: () => queryClient }))
vi.mock("next/navigation", () => ({ useRouter: () => navigation }))
beforeEach(() => {
  queryClient.fetchQuery.mockReset()
})

describe("GuestGate", () => {
  it("waits for verification before showing guest content", () => {
    queryClient.fetchQuery.mockReturnValue(new Promise(() => {}))
    render(<GuestGate>Registration form</GuestGate>)
    expect(screen.getByRole("status")).toHaveTextContent(
      "Checking your session"
    )
    expect(screen.queryByText("Registration form")).not.toBeInTheDocument()
  })

  it("admits anonymous users and retains admission during registration", async () => {
    queryClient.fetchQuery.mockRejectedValue(
      new ApiError("Missing session", 401)
    )
    const view = render(<GuestGate>Registration form</GuestGate>)
    expect(await screen.findByText("Registration form")).toBeInTheDocument()
    queryClient.fetchQuery.mockResolvedValue({ id: "newly-registered-user" })
    view.rerender(<GuestGate>Continue registration</GuestGate>)
    expect(screen.getByText("Continue registration")).toBeInTheDocument()
    expect(queryClient.fetchQuery).toHaveBeenCalledOnce()
    expect(navigation.replace).not.toHaveBeenCalled()
  })

  it("redirects an existing account to the dashboard", async () => {
    queryClient.fetchQuery.mockResolvedValue({ id: "existing-user" })
    render(<GuestGate>Registration form</GuestGate>)
    await waitFor(() =>
      expect(navigation.replace).toHaveBeenCalledWith("/dashboard")
    )
    expect(screen.queryByText("Registration form")).not.toBeInTheDocument()
  })

  it("requires retry after a service failure instead of admitting a guest", async () => {
    queryClient.fetchQuery.mockRejectedValueOnce(
      new ApiError("Service unavailable", 503)
    )
    queryClient.fetchQuery.mockRejectedValueOnce(
      new ApiError("Missing session", 401)
    )
    render(<GuestGate>Registration form</GuestGate>)
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Service unavailable"
    )
    expect(screen.queryByText("Registration form")).not.toBeInTheDocument()
    await userEvent
      .setup()
      .click(screen.getByRole("button", { name: "Try again" }))
    expect(await screen.findByText("Registration form")).toBeInTheDocument()
    expect(queryClient.fetchQuery).toHaveBeenCalledTimes(2)
  })

  it("rejects a malformed successful session response", async () => {
    queryClient.fetchQuery.mockResolvedValue({})
    render(<GuestGate>Registration form</GuestGate>)
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "The session response was invalid"
    )
    expect(navigation.replace).not.toHaveBeenCalled()
  })
})
