import "@testing-library/jest-dom/vitest"
import { cleanup, configure } from "@testing-library/react"
import { afterAll, afterEach, beforeAll, beforeEach, vi } from "vitest"
import { clearAccessToken } from "@/features/auth/lib/access-token"
import { server } from "./mocks/server"

// Shared CI runners can take longer than the 1 s default to show async UI.
configure({ asyncUtilTimeout: 5_000 })

// An HTTPS reserved test origin keeps requests away from developer services.
beforeAll(() => {
  server.listen({ onUnhandledFrame: "error" })
})

beforeEach(() =>
  vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "https://api.vmis.test")
)

afterEach(() => {
  cleanup()
  server.resetHandlers()
  clearAccessToken()
  window.localStorage.clear()
  window.sessionStorage.clear()
  window.history.replaceState(null, "", "/")
  vi.useRealTimers()
})

afterAll(() => server.close())
