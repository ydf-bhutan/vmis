import { http, HttpResponse } from "msw/http"
import { describe, expect, it } from "vitest"
import { login, logout, refreshAccessToken } from "@/features/auth/api/auth-api"
import {
  getAccessToken,
  setAccessToken,
} from "@/features/auth/lib/access-token"
import { server } from "@/tests/mocks/server"
import { apiOrigin, tokenResponse } from "./fixtures"

function deferred() {
  let resolve!: () => void
  const promise = new Promise<void>((done) => {
    resolve = done
  })
  return { promise, resolve }
}

describe("permission identity during session changes", () => {
  it("does not restore an old access token when refresh finishes after logout", async () => {
    const started = deferred(),
      release = deferred()
    setAccessToken("old-token")
    server.use(
      http.post(`${apiOrigin}/api/v1/auth/refresh`, async () => {
        started.resolve()
        await release.promise
        return HttpResponse.json(tokenResponse())
      }),
      http.post(`${apiOrigin}/api/v1/auth/logout`, () =>
        HttpResponse.json({ data: null })
      )
    )
    const refreshed = refreshAccessToken().catch((error: unknown) => error)
    await started.promise
    await logout()
    release.resolve()
    expect(await refreshed).toBeInstanceOf(Error)
    expect(getAccessToken()).toBeNull()
  })

  it("does not erase a new identity when an older refresh fails", async () => {
    const started = deferred(),
      release = deferred()
    setAccessToken("old-token")
    server.use(
      http.post(`${apiOrigin}/api/v1/auth/refresh`, async () => {
        started.resolve()
        await release.promise
        return HttpResponse.json({ detail: "Expired" }, { status: 401 })
      }),
      http.post(`${apiOrigin}/api/v1/auth/login`, () =>
        HttpResponse.json(tokenResponse())
      )
    )
    const refreshed = refreshAccessToken().catch((error: unknown) => error)
    await started.promise
    await login({ email: "new@example.test", password: "synthetic-password" })
    release.resolve()
    expect(await refreshed).toBeInstanceOf(Error)
    expect(getAccessToken()).toBe("synthetic-access-token")
  })
})
