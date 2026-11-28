import { screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { describe, expect, it, vi } from "vitest"
import { SecurityPanel } from "@/features/account/components/security-panel"
import {
  getAccessToken,
  setAccessToken,
} from "@/features/auth/lib/access-token"
import { userQueryKeys } from "@/features/users/api/query-keys"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"
import { apiOrigin, currentUser } from "./fixtures"

const navigation = vi.hoisted(() => ({ replace: vi.fn() }))
vi.mock("next/navigation", () => ({ useRouter: () => navigation }))

async function fillPasswords(confirmation = " new synthetic password ") {
  const user = userEvent.setup()
  await user.type(
    screen.getByLabelText("Current password"),
    "old synthetic password"
  )
  await user.type(
    screen.getByLabelText("New password"),
    " new synthetic password "
  )
  await user.type(screen.getByLabelText("Confirm new password"), confirmation)
  return user
}

describe("account security form and authenticated transport", () => {
  it("changes the password, clears credentials and private cache, then returns to login", async () => {
    setAccessToken("valid-token")
    let body: unknown
    let authorization: string | null = null
    server.use(
      http.post(
        `${apiOrigin}/api/v1/auth/change-password`,
        async ({ request }) => {
          body = await request.json()
          authorization = request.headers.get("Authorization")
          return HttpResponse.json({
            success: true,
            message: "Password changed",
            data: null,
          })
        }
      )
    )
    const { queryClient } = renderWithProviders(<SecurityPanel />)
    queryClient.setQueryDefaults(userQueryKeys.current(), { gcTime: Infinity })
    queryClient.setQueryData(userQueryKeys.current(), currentUser)
    const user = await fillPasswords()
    await user.click(screen.getByRole("button", { name: "Change password" }))
    await waitFor(() =>
      expect(navigation.replace).toHaveBeenCalledWith("/login")
    )
    expect(body).toEqual({
      current_password: "old synthetic password",
      new_password: " new synthetic password ",
    })
    expect(authorization).toBe("Bearer valid-token")
    expect(getAccessToken()).toBeNull()
    expect(queryClient.getQueryCache().getAll()).toHaveLength(0)
    expect(screen.getByLabelText("Current password")).toHaveValue("")
    expect(screen.getByLabelText("New password")).toHaveValue("")
    expect(screen.getByLabelText("Confirm new password")).toHaveValue("")
  })

  it.each([
    [400, "Current password is incorrect."],
    [429, "Too many password attempts. Try again in 15 minutes."],
  ])("preserves the session and form after HTTP %s", async (status, detail) => {
    setAccessToken("valid-token")
    server.use(
      http.post(`${apiOrigin}/api/v1/auth/change-password`, () =>
        HttpResponse.json({ detail }, { status })
      )
    )
    renderWithProviders(<SecurityPanel />)
    const user = await fillPasswords()
    await user.click(screen.getByRole("button", { name: "Change password" }))
    expect(await screen.findByRole("alert")).toHaveTextContent(detail)
    expect(screen.getByLabelText("Current password")).toHaveValue(
      "old synthetic password"
    )
    expect(screen.getByLabelText("New password")).toHaveValue(
      " new synthetic password "
    )
    expect(
      screen.getByRole("button", { name: "Change password" })
    ).toBeEnabled()
    expect(getAccessToken()).toBe("valid-token")
    expect(navigation.replace).not.toHaveBeenCalled()
  })

  it("rejects mismatched confirmation before sending credentials", async () => {
    let requests = 0
    server.use(
      http.post(`${apiOrigin}/api/v1/auth/change-password`, () => {
        requests += 1
        return HttpResponse.json({ success: true, data: null })
      })
    )
    renderWithProviders(<SecurityPanel />)
    const user = await fillPasswords("different synthetic password")
    await user.click(screen.getByRole("button", { name: "Change password" }))
    expect(screen.getByText("Passwords do not match.")).toBeVisible()
    expect(requests).toBe(0)
    expect(navigation.replace).not.toHaveBeenCalled()
  })
})
