import { expect, test } from "@playwright/test"

import { api, apiResponse, signIn } from "./support"

test("the login recovery link leads to the password recovery page", async ({
  page,
}) => {
  await page.goto("/login")
  await expect(
    page.getByRole("heading", { name: "Welcome to VMIS" })
  ).toBeVisible()
  await page.getByRole("link", { name: "Forgot password?" }).click()
  await expect(page).toHaveURL(/\/forgot-password$/)
  await expect(
    page.getByRole("heading", { name: "Recover your password" })
  ).toBeVisible()
  await page.getByRole("button", { name: "Back to login" }).click()
  await expect(page).toHaveURL(/\/login$/)
})

test("a guest is redirected when opening a protected page", async ({
  page,
}) => {
  await page.goto("/dashboard")
  await expect(page).toHaveURL(/\/login(?:\?|$)/)
  await expect(page.getByRole("textbox", { name: "Email" })).toBeVisible()
})

test("login sets an HttpOnly refresh cookie and restores the browser session", async ({
  page,
  context,
}, testInfo) => {
  await signIn(page, testInfo, "viewer")
  const cookies = await context.cookies(api("/auth/refresh"))
  expect(
    cookies.some(({ name, httpOnly }) => name === "vmis_refresh" && httpOnly)
  ).toBe(true)
  const [refresh] = await Promise.all([
    apiResponse(page, "POST", "/auth/refresh"),
    page.reload(),
  ])
  expect(refresh.status()).toBe(200)
  await expect(page).toHaveURL(/\/dashboard\/?$/)
  await expect(
    page.getByRole("link", { name: "Forgot password?" })
  ).toHaveCount(0)
})

test("reloading while the session is being renewed keeps the user signed in", async ({
  page,
  context,
}, testInfo) => {
  await signIn(page, testInfo, "viewer")
  const heading = page.getByRole("heading", { name: "Dashboard", exact: true })
  await expect(heading).toBeVisible()
  const refreshCookie = async () =>
    (await context.cookies(api("/auth/refresh"))).find(
      ({ name }) => name === "vmis_refresh"
    )?.value
  const before = await refreshCookie()

  // The server renews the session, but the reload happens before the browser
  // receives the new cookie. Node's fetch keeps it out of the browser.
  const renewed = Promise.withResolvers<number>()
  const reloaded = Promise.withResolvers<void>()
  await page.route(
    "**/api/v1/auth/refresh",
    async (route) => {
      const request = route.request()
      const response = await fetch(request.url(), {
        method: "POST",
        headers: await request.allHeaders(),
      })
      renewed.resolve(response.status)
      await reloaded.promise
      await route.abort().catch(() => undefined)
    },
    { times: 1 }
  )
  await page.reload({ waitUntil: "commit" })
  expect(await renewed.promise).toBe(200)
  expect(await refreshCookie()).toBe(before)

  const [retried] = await Promise.all([
    apiResponse(page, "POST", "/auth/refresh"),
    page.reload().finally(() => reloaded.resolve()),
  ])
  expect(retried.status()).toBe(200)
  await expect(heading).toBeVisible()
  await expect(page).toHaveURL(/\/dashboard\/?$/)
  expect(await refreshCookie()).not.toBe(before)
})
