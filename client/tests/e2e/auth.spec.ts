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
