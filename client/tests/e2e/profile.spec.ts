import { expect, test } from "@playwright/test"

import { apiResponse, signIn } from "./support"

test("a volunteer profile change survives a fresh page load", async ({
  page,
}, testInfo) => {
  await signIn(page, testInfo, "profile")
  await page.goto("/dashboard/profile")
  await page
    .getByRole("link", { name: "Edit personal details", exact: true })
    .click()
  const phone = page.getByRole("textbox", {
    name: "Contact number",
    exact: true,
  })
  await expect(phone).toHaveValue("17123456")
  await phone.fill("17123457")
  const [saved] = await Promise.all([
    apiResponse(page, "PATCH", "/me/portfolio/personal"),
    page.getByRole("button", { name: "Save changes", exact: true }).click(),
  ])
  expect(saved.status()).toBe(200)
  await expect(page).toHaveURL(/\/dashboard\/profile$/)

  await page.reload()
  await page
    .getByRole("link", { name: "Edit personal details", exact: true })
    .click()
  await expect(phone).toHaveValue("17123457")
})
