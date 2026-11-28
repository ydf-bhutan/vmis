import { expect, test } from "@playwright/test"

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

test("a staging account stays signed in after a page reload", async ({
  page,
}) => {
  const email = process.env.VMIS_E2E_EMAIL
  const password = process.env.VMIS_E2E_PASSWORD
  test.skip(
    !process.env.VMIS_E2E_BASE_URL || !email || !password,
    "Requires an isolated deployment and a verified synthetic account"
  )
  if (!email || !password) return

  await page.goto("/login")
  await page.getByLabel("Email", { exact: true }).fill(email)
  await page.getByLabel("Password", { exact: true }).fill(password)
  await page.getByRole("button", { name: "Login", exact: true }).click()
  await expect(page).toHaveURL(/\/dashboard(?:\/|$)/)
  const [refresh] = await Promise.all([
    page.waitForResponse(
      (response) =>
        new URL(response.url()).pathname === "/api/v1/auth/refresh" &&
        response.request().method() === "POST"
    ),
    page.reload(),
  ])
  expect(refresh.ok()).toBe(true)
  await expect(page).toHaveURL(/\/dashboard(?:\/|$)/)
  await expect(
    page.getByRole("link", { name: "Forgot password?" })
  ).toHaveCount(0)
})
