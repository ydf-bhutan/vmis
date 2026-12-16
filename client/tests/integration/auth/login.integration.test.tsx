import { screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { describe, expect, it, vi } from "vitest"
import { LoginForm } from "@/features/auth/components/login-form"
import { getAccessToken } from "@/features/auth/lib/access-token"
import { userQueryKeys } from "@/features/users/api/query-keys"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"
import { apiOrigin, currentUser, tokenResponse } from "./fixtures"

const navigation = vi.hoisted(() => ({ replace: vi.fn() }))
vi.mock("next/navigation", () => ({ useRouter: () => navigation }))

describe("login form, mutation and HTTP transport", () => {
  it("sends credentials, stores the access token in memory and clears the prior identity", async () => {
    let body: unknown
    const fetchSpy = vi.spyOn(globalThis, "fetch")
    server.use(
      http.post(`${apiOrigin}/api/v1/auth/login`, async ({ request }) => {
        body = await request.json()
        return HttpResponse.json(tokenResponse())
      })
    )
    const user = userEvent.setup()
    const { queryClient } = renderWithProviders(<LoginForm />)
    queryClient.setQueryDefaults(userQueryKeys.current(), { gcTime: Infinity })
    queryClient.setQueryData(userQueryKeys.current(), currentUser)
    queryClient.setQueryData(["private-resources", "old-account"], {
      secret: "fixture",
    })

    await user.type(screen.getByLabelText("Email"), " person@example.com ")
    await user.type(screen.getByLabelText("Password"), " synthetic password ")
    await user.click(screen.getByRole("button", { name: "Login" }))

    await waitFor(() =>
      expect(navigation.replace).toHaveBeenCalledWith("/dashboard")
    )
    expect(body).toEqual({
      email: "person@example.com",
      password: " synthetic password ",
    })
    // Observe the call without replacing fetch; MSW normalizes Request metadata.
    expect(fetchSpy).toHaveBeenCalledWith(
      `${apiOrigin}/api/v1/auth/login`,
      expect.objectContaining({ credentials: "include" })
    )
    expect(getAccessToken()).toBe("synthetic-access-token")
    expect(queryClient.getQueryData(userQueryKeys.current())).toBeUndefined()
    expect(
      queryClient.getQueryData(["private-resources", "old-account"])
    ).toBeUndefined()
    expect(localStorage.length).toBe(0)
    expect(sessionStorage.length).toBe(0)
    queryClient.clear()
  })

  it("renders a rejected login, preserves the input and allows a successful retry", async () => {
    let requests = 0
    server.use(
      http.post(`${apiOrigin}/api/v1/auth/login`, () => {
        requests += 1
        return requests === 1
          ? HttpResponse.json(
              { detail: "Invalid credentials" },
              { status: 401 }
            )
          : HttpResponse.json(tokenResponse())
      })
    )
    const user = userEvent.setup()
    renderWithProviders(<LoginForm />)
    await user.type(screen.getByLabelText("Email"), "person@example.com")
    await user.type(screen.getByLabelText("Password"), "wrong-password")
    await user.click(screen.getByRole("button", { name: "Login" }))

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Invalid credentials"
    )
    expect(screen.getByRole("alert")).toHaveTextContent(
      "After several failed attempts, wait a few minutes or reset your password."
    )
    expect(screen.getByLabelText("Email")).toHaveValue("person@example.com")
    expect(screen.getByLabelText("Password")).toHaveValue("wrong-password")
    expect(navigation.replace).not.toHaveBeenCalled()
    expect(getAccessToken()).toBeNull()

    await user.clear(screen.getByLabelText("Password"))
    await user.type(screen.getByLabelText("Password"), "correct-password")
    await user.click(screen.getByRole("button", { name: "Login" }))
    await waitFor(() =>
      expect(navigation.replace).toHaveBeenCalledWith("/dashboard")
    )
    expect(requests).toBe(2)
  })

  it("prevents duplicate submissions while the HTTP request is pending", async () => {
    let release!: () => void
    const pending = new Promise<void>((resolve) => {
      release = resolve
    })
    let requests = 0
    server.use(
      http.post(`${apiOrigin}/api/v1/auth/login`, async () => {
        requests += 1
        await pending
        return HttpResponse.json(tokenResponse())
      })
    )
    const user = userEvent.setup()
    renderWithProviders(<LoginForm />)
    await user.type(screen.getByLabelText("Email"), "person@example.com")
    await user.type(screen.getByLabelText("Password"), "synthetic-password")
    await user.click(screen.getByRole("button", { name: "Login" }))
    try {
      const submit = await screen.findByRole("button", {
        name: "Signing in...",
      })
      expect(submit).toBeDisabled()
      expect(screen.getByLabelText("Email")).toBeDisabled()
      await user.click(submit)
      expect(requests).toBe(1)
      expect(navigation.replace).not.toHaveBeenCalled()
    } finally {
      release()
    }
    await waitFor(() =>
      expect(navigation.replace).toHaveBeenCalledWith("/dashboard")
    )
  })
})
