import { screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { describe, expect, it, vi } from "vitest"
import { AuthGate } from "@/features/auth/components/auth-gate"
import { GuestGate } from "@/features/auth/components/guest-gate"
import { useLogout } from "@/features/auth/hooks/use-logout"
import {
  getAccessToken,
  setAccessToken,
} from "@/features/auth/lib/access-token"
import { getCurrentUser } from "@/features/users/api/users-api"
import { userQueryKeys } from "@/features/users/api/query-keys"
import { Button } from "@/components/ui/button"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"
import {
  apiOrigin,
  currentUser,
  identityResponse,
  tokenResponse,
} from "./fixtures"

const navigation = vi.hoisted(() => ({ replace: vi.fn() }))
vi.mock("next/navigation", () => ({ useRouter: () => navigation }))

describe("session gates with real query and authentication layers", () => {
  it("restores a session through refresh before showing protected content", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch")
    const calls: string[] = []
    server.use(
      http.post(`${apiOrigin}/api/v1/auth/refresh`, () => {
        calls.push("refresh")
        return HttpResponse.json(tokenResponse("restored-token"))
      }),
      http.get(`${apiOrigin}/api/v1/auth/me`, ({ request }) => {
        calls.push("me")
        expect(request.headers.get("Authorization")).toBe(
          "Bearer restored-token"
        )
        return HttpResponse.json(identityResponse)
      })
    )
    renderWithProviders(
      <AuthGate>
        <p>Private dashboard</p>
      </AuthGate>
    )
    expect(screen.queryByText("Private dashboard")).not.toBeInTheDocument()
    expect(await screen.findByText("Private dashboard")).toBeVisible()
    expect(calls).toEqual(["refresh", "me"])
    expect(fetchSpy).toHaveBeenCalledWith(
      `${apiOrigin}/api/v1/auth/refresh`,
      expect.objectContaining({ credentials: "include" })
    )
  })

  it("refreshes an expired bearer token once and retries the identity request", async () => {
    setAccessToken("expired-token")
    const headers: (string | null)[] = []
    let refreshes = 0
    server.use(
      http.get(`${apiOrigin}/api/v1/auth/me`, ({ request }) => {
        headers.push(request.headers.get("Authorization"))
        return headers.length === 1
          ? HttpResponse.json(
              { detail: "Invalid bearer token" },
              { status: 401 }
            )
          : HttpResponse.json(identityResponse)
      }),
      http.post(`${apiOrigin}/api/v1/auth/refresh`, () => {
        refreshes += 1
        return HttpResponse.json(tokenResponse("renewed-token"))
      })
    )
    renderWithProviders(
      <AuthGate>
        <p>Private dashboard</p>
      </AuthGate>
    )
    expect(await screen.findByText("Private dashboard")).toBeVisible()
    expect(headers).toEqual(["Bearer expired-token", "Bearer renewed-token"])
    expect(refreshes).toBe(1)
  })

  it("shares one in-flight refresh across simultaneous private requests", async () => {
    let refreshes = 0
    server.use(
      http.post(`${apiOrigin}/api/v1/auth/refresh`, () => {
        refreshes += 1
        return HttpResponse.json(tokenResponse())
      }),
      http.get(`${apiOrigin}/api/v1/auth/me`, () =>
        HttpResponse.json(identityResponse)
      )
    )
    const users = await Promise.all([
      getCurrentUser(),
      getCurrentUser(),
      getCurrentUser(),
    ])
    expect(users).toEqual([currentUser, currentUser, currentUser])
    expect(refreshes).toBe(1)
  })

  it.each(["refresh", "retried identity"])(
    "redirects to login when %s rejects the session",
    async (failure) => {
      setAccessToken("expired-token")
      let refreshes = 0
      let identities = 0
      server.use(
        http.post(`${apiOrigin}/api/v1/auth/refresh`, () => {
          refreshes += 1
          return failure === "refresh"
            ? HttpResponse.json(
                { detail: "Invalid refresh session" },
                { status: 401 }
              )
            : HttpResponse.json(tokenResponse())
        }),
        http.get(`${apiOrigin}/api/v1/auth/me`, () => {
          identities += 1
          return HttpResponse.json(
            { detail: "Invalid bearer token" },
            { status: 401 }
          )
        })
      )
      renderWithProviders(
        <AuthGate>
          <p>Private dashboard</p>
        </AuthGate>
      )
      await waitFor(() =>
        expect(navigation.replace).toHaveBeenCalledWith("/login")
      )
      expect(screen.queryByText("Private dashboard")).not.toBeInTheDocument()
      expect(getAccessToken()).toBeNull()
      expect(refreshes).toBe(1)
      expect(identities).toBe(failure === "refresh" ? 1 : 2)
    }
  )

  it("shows a recoverable service error and retries without treating it as logout", async () => {
    setAccessToken("valid-token")
    let identities = 0
    server.use(
      http.get(`${apiOrigin}/api/v1/auth/me`, () => {
        identities += 1
        return identities === 1
          ? HttpResponse.json(
              { detail: "Service unavailable" },
              { status: 503 }
            )
          : HttpResponse.json(identityResponse)
      })
    )
    const user = userEvent.setup()
    renderWithProviders(
      <AuthGate>
        <p>Private dashboard</p>
      </AuthGate>
    )
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Service unavailable"
    )
    expect(navigation.replace).not.toHaveBeenCalled()
    await user.click(screen.getByRole("button", { name: "Try again" }))
    expect(await screen.findByText("Private dashboard")).toBeVisible()
    expect(identities).toBe(2)
    expect(getAccessToken()).toBe("valid-token")
  })

  it("admits guests when no refresh session exists", async () => {
    server.use(
      http.post(`${apiOrigin}/api/v1/auth/refresh`, () =>
        HttpResponse.json({ detail: "Missing refresh cookie" }, { status: 401 })
      )
    )
    renderWithProviders(
      <GuestGate>
        <p>Public login form</p>
      </GuestGate>
    )
    expect(await screen.findByText("Public login form")).toBeVisible()
    expect(navigation.replace).not.toHaveBeenCalled()
  })

  it("redirects an authenticated guest away from login", async () => {
    setAccessToken("valid-token")
    server.use(
      http.get(`${apiOrigin}/api/v1/auth/me`, () =>
        HttpResponse.json(identityResponse)
      )
    )
    renderWithProviders(
      <GuestGate>
        <p>Public login form</p>
      </GuestGate>
    )
    await waitFor(() =>
      expect(navigation.replace).toHaveBeenCalledWith("/dashboard")
    )
    expect(screen.queryByText("Public login form")).not.toBeInTheDocument()
  })
})

function LogoutControl() {
  const logout = useLogout()
  return (
    <>
      <Button onClick={() => logout.mutate()} disabled={logout.isPending}>
        Sign out
      </Button>
      {logout.isSuccess && <p role="status">Signed out</p>}
      {logout.isError && <p role="alert">{logout.error.message}</p>}
    </>
  )
}

describe("logout mutation and transport", () => {
  it.each([200, 503])(
    "clears credentials and cached identity after HTTP %s",
    async (status) => {
      const fetchSpy = vi.spyOn(globalThis, "fetch")
      setAccessToken("valid-token")
      let requests = 0
      server.use(
        http.post(`${apiOrigin}/api/v1/auth/logout`, () => {
          requests += 1
          return HttpResponse.json(
            status === 200
              ? { success: true, message: "Logout successful", data: null }
              : { detail: "Service unavailable" },
            { status }
          )
        })
      )
      const user = userEvent.setup()
      const { queryClient } = renderWithProviders(<LogoutControl />)
      queryClient.setQueryDefaults(userQueryKeys.current(), {
        gcTime: Infinity,
      })
      queryClient.setQueryData(userQueryKeys.current(), currentUser)
      queryClient.setQueryData(["private-resources", "old-account"], {
        secret: "fixture",
      })
      await user.click(screen.getByRole("button", { name: "Sign out" }))
      expect(
        await screen.findByRole(status === 200 ? "status" : "alert")
      ).toHaveTextContent(status === 200 ? "Signed out" : "Service unavailable")
      expect(getAccessToken()).toBeNull()
      expect(queryClient.getQueryData(userQueryKeys.current())).toBeUndefined()
      expect(
        queryClient.getQueryData(["private-resources", "old-account"])
      ).toBeUndefined()
      expect(requests).toBe(1)
      expect(fetchSpy).toHaveBeenCalledWith(
        `${apiOrigin}/api/v1/auth/logout`,
        expect.objectContaining({ credentials: "include" })
      )
      queryClient.clear()
    }
  )
})
