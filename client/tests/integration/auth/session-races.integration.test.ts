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
    const calls: string[] = []
    setAccessToken("old-token")
    server.use(
      http.post(`${apiOrigin}/api/v1/auth/refresh`, async () => {
        started.resolve()
        await release.promise
        calls.push("refresh")
        return HttpResponse.json(tokenResponse())
      }),
      http.post(`${apiOrigin}/api/v1/auth/logout`, () => {
        calls.push("logout")
        return HttpResponse.json({ data: null })
      })
    )
    const refreshed = refreshAccessToken().catch((error: unknown) => error)
    await started.promise
    const loggedOut = logout()
    expect(getAccessToken()).toBeNull()
    release.resolve()
    expect(await refreshed).toBeInstanceOf(Error)
    await loggedOut
    // Logout waits so the older refresh cannot write its cookie afterwards.
    expect(calls).toEqual(["refresh", "logout"])
    expect(getAccessToken()).toBeNull()
  })

  it("does not erase a new identity when an older refresh fails", async () => {
    const started = deferred(),
      release = deferred()
    const calls: string[] = []
    setAccessToken("old-token")
    server.use(
      http.post(`${apiOrigin}/api/v1/auth/refresh`, async () => {
        started.resolve()
        await release.promise
        calls.push("refresh")
        return HttpResponse.json({ detail: "Expired" }, { status: 401 })
      }),
      http.post(`${apiOrigin}/api/v1/auth/login`, () => {
        calls.push("login")
        return HttpResponse.json(tokenResponse())
      })
    )
    const refreshed = refreshAccessToken().catch((error: unknown) => error)
    await started.promise
    const loggedIn = login({
      email: "new@example.test",
      password: "synthetic-password",
    })
    release.resolve()
    expect(await refreshed).toBeInstanceOf(Error)
    await loggedIn
    expect(calls).toEqual(["refresh", "login"])
    expect(getAccessToken()).toBe("synthetic-access-token")
  })
})
