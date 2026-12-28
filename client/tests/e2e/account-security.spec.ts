import { randomUUID } from "node:crypto"
import { expect, test } from "@playwright/test"

import { accountEmail, apiResponse, fillPassword, signIn } from "./support"

test("password change invalidates a second session and replaces the old password", async ({
  page,
  browser,
}, info) => {
  const other = await browser.newContext({ baseURL: info.project.use.baseURL })
  try {
    const otherPage = await other.newPage()
    await signIn(otherPage, info, "security")
    await signIn(page, info, "security")
    await page.goto("/dashboard/settings/security")
    const replacement = randomUUID()
    await fillPassword(page, "Current password")
    await fillPassword(page, "New password", replacement)
    await fillPassword(page, "Confirm new password", replacement)
    const [changed] = await Promise.all([
      apiResponse(page, "POST", "/auth/change-password"),
      page
        .getByRole("button", { name: "Change password", exact: true })
        .click(),
    ])
    expect(changed.status()).toBe(200)
    await expect(page).toHaveURL(/\/login$/)
    await otherPage.reload()
    await expect(otherPage).toHaveURL(/\/login(?:\?|$)/)

    await page
      .getByLabel("Email", { exact: true })
      .fill(accountEmail(info, "security"))
    await fillPassword(page, "Password")
    const [blocked] = await Promise.all([
      apiResponse(page, "POST", "/auth/login"),
      page.getByRole("button", { name: "Login", exact: true }).click(),
    ])
    expect(blocked.status()).toBe(401)
    await signIn(page, info, "security", replacement)
    await page
      .getByRole("button", { name: accountEmail(info, "security") })
      .click()
    const [logout] = await Promise.all([
      apiResponse(page, "POST", "/auth/logout"),
      page.getByRole("menuitem", { name: "Log out" }).click(),
    ])
    expect(logout.status()).toBe(200)
    await page.goto("/dashboard")
    await expect(page).toHaveURL(/\/login(?:\?|$)/)
  } finally {
    await other.close()
  }
})
