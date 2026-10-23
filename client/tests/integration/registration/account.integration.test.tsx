import { act, renderHook } from "@testing-library/react"
import { QueryClientProvider } from "@tanstack/react-query"
import { http, HttpResponse } from "msw/http"
import { beforeEach, describe, expect, it } from "vitest"
import {
  getAccessToken,
  setAccessToken,
} from "@/features/auth/lib/access-token"
import {
  registrationRequest,
  setRegistrationOwner,
} from "@/features/registration/api/registration-api"
import { useRegistrationAccount } from "@/features/registration/hooks/use-registration-account"
import type { AccountInput } from "@/features/registration/types/api"
import { userQueryKeys } from "@/features/users/api/query-keys"
import { createTestQueryClient } from "@/tests/render"
import { server } from "@/tests/mocks/server"

const origin = "https://api.vmis.test"
const account: AccountInput = {
  username: "volunteer",
  email: " Volunteer@Example.Test ",
  password: "synthetic-password",
  first_name: "Test",
  middle_name: null,
  last_name: "Volunteer",
}
const user = {
  id: "volunteer-1",
  email: "volunteer@example.test",
  username: "volunteer",
  status: "ACTIVE",
  permissions: [],
}
const status = {
  account: { created: true, email_verified: false },
  volunteer: { volunteer_role: false },
}

beforeEach(() => setRegistrationOwner(""))

describe("registration account and authenticated API", () => {
  it("creates an account, signs in, restores identity, and starts volunteer registration", async () => {
    const requests: string[] = []
    server.use(
      http.post(`${origin}/api/v1/volunteers/register`, async ({ request }) => {
        const body = (await request.json()) as AccountInput
        expect(body.email).toBe("volunteer@example.test")
        requests.push("register")
        return HttpResponse.json({ data: { id: user.id } })
      }),
      http.post(`${origin}/api/v1/auth/login`, async ({ request }) => {
        const body = (await request.json()) as { email: string }
        expect(body.email).toBe("volunteer@example.test")
        requests.push("login")
        return HttpResponse.json({
          data: { access_token: "registration-access" },
        })
      }),
      http.get(`${origin}/api/v1/auth/me`, ({ request }) => {
        expect(request.headers.get("authorization")).toBe(
          "Bearer registration-access"
        )
        requests.push("identity")
        return HttpResponse.json({ data: user })
      }),
      http.get(`${origin}/api/v1/me/onboarding-status`, () => {
        requests.push("status")
        return HttpResponse.json({ data: status })
      }),
      http.post(`${origin}/api/v1/me/volunteer-registration`, () => {
        requests.push("volunteer")
        return HttpResponse.json({ data: { id: user.id } })
      }),
      http.get(`${origin}/api/v1/me/profile`, () => {
        requests.push("profile")
        return HttpResponse.json({ data: { first_name: "Test" } })
      })
    )
    const queryClient = createTestQueryClient()
    queryClient.setQueryData(userQueryKeys.current(), { id: "previous-user" })
    const { result } = renderHook(() => useRegistrationAccount(), {
      wrapper: ({ children }) => (
        <QueryClientProvider client={queryClient}>
          {children}
        </QueryClientProvider>
      ),
    })

    let output:
      Awaited<ReturnType<typeof result.current.authenticate>> | undefined
    await act(async () => {
      output = await result.current.authenticate("volunteer", "new", account)
    })

    expect(output).toMatchObject({
      account: { id: user.id, email: user.email, verified: false },
      profile: { first_name: "Test" },
    })
    expect(result.current.account?.id).toBe(user.id)
    expect(getAccessToken()).toBe("registration-access")
    expect(queryClient.getQueryData(userQueryKeys.current())).toBeUndefined()
    expect(requests).toEqual([
      "register",
      "login",
      "identity",
      "identity",
      "status",
      "volunteer",
      "profile",
    ])
    queryClient.clear()
  })

  it("stops owner-scoped writes when the signed-in identity changes", async () => {
    setAccessToken("different-account-access")
    setRegistrationOwner("expected-volunteer")
    let writes = 0
    server.use(
      http.get(`${origin}/api/v1/auth/me`, () =>
        HttpResponse.json({ data: { id: "different-volunteer" } })
      ),
      http.post(`${origin}/api/v1/me/volunteer-registration`, () => {
        writes += 1
        return HttpResponse.json({ data: {} })
      })
    )

    await expect(
      registrationRequest("/me/volunteer-registration", "POST")
    ).rejects.toThrow("signed-in account changed")
    expect(writes).toBe(0)
  })
})
