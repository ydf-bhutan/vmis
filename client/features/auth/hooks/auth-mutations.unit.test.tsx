import { QueryClientProvider } from "@tanstack/react-query"
import { act, renderHook } from "@testing-library/react"
import type { ReactNode } from "react"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { login, logout } from "@/features/auth/api/auth-api"
import { userQueryKeys } from "@/features/users/api/query-keys"
import { createTestQueryClient } from "@/tests/render"
import { useLogin } from "./use-login"
import { useLogout } from "./use-logout"

vi.mock("@/features/auth/api/auth-api", () => ({
  login: vi.fn(),
  logout: vi.fn(),
}))
beforeEach(() => {
  vi.mocked(login).mockReset()
  vi.mocked(logout).mockReset()
})

function providers() {
  const queryClient = createTestQueryClient()
  // Keep this intentionally unobserved cache entry until the mutation settles.
  queryClient.setQueryDefaults(userQueryKeys.all, { gcTime: Infinity })
  queryClient.setQueryData(userQueryKeys.current(), { id: "previous-user" })
  function wrapper({ children }: { children: ReactNode }) {
    return (
      <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
    )
  }
  return { queryClient, wrapper }
}

describe("auth mutation hooks", () => {
  it("removes cached user queries after successful login", async () => {
    vi.mocked(login).mockResolvedValue(undefined)
    const { queryClient, wrapper } = providers()
    const { result } = renderHook(useLogin, { wrapper })
    const credentials = {
      email: "person@example.com",
      password: "synthetic-password",
    }
    await act(async () => {
      await result.current.mutateAsync(credentials)
    })
    expect(login).toHaveBeenCalledWith(credentials, undefined, undefined)
    expect(queryClient.getQueryData(userQueryKeys.current())).toBeUndefined()
    queryClient.clear()
  })

  it("retains cached state when login fails", async () => {
    vi.mocked(login).mockRejectedValue(new Error("Invalid credentials"))
    const { queryClient, wrapper } = providers()
    const { result } = renderHook(useLogin, { wrapper })
    await act(async () => {
      await expect(
        result.current.mutateAsync({
          email: "person@example.com",
          password: "incorrect",
        })
      ).rejects.toThrow("Invalid credentials")
    })
    expect(queryClient.getQueryData(userQueryKeys.current())).toEqual({
      id: "previous-user",
    })
    queryClient.clear()
  })

  it.each([false, true])(
    "removes cached user state when logout settles (failure: %s)",
    async (fails) => {
      if (fails) vi.mocked(logout).mockRejectedValue(new Error("Unavailable"))
      else vi.mocked(logout).mockResolvedValue(undefined)
      const { queryClient, wrapper } = providers()
      const { result } = renderHook(useLogout, { wrapper })
      await act(async () => {
        if (fails)
          await expect(result.current.mutateAsync()).rejects.toThrow(
            "Unavailable"
          )
        else await result.current.mutateAsync()
      })
      expect(queryClient.getQueryData(userQueryKeys.current())).toBeUndefined()
      queryClient.clear()
    }
  )
})
