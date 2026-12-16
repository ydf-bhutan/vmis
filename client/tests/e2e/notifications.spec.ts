import { expect, test } from "@playwright/test"

import { dataFrom, requestAs, signIn } from "./support"

test("a private inbox receipt can be read and retains that state on reload", async ({
  page,
}, info) => {
  const viewer = await signIn(page, info, "viewer")
  const title = "E2E onboarding reminder"
  const otherInbox = await dataFrom<{ title: string }[]>(
    await requestAs(page.request, "GET", "/me/notifications", viewer)
  )
  expect(otherInbox.some((item) => item.title === title)).toBe(false)
  await page.context().clearCookies()
  await signIn(page, info, "member")
  await page.goto("/dashboard/notifications")
  await expect(page.getByText(title, { exact: true })).toBeVisible()
  const rowActions = page.getByRole("button", {
    name: `Actions for ${title}`,
    exact: true,
  })
  await rowActions.click()
  await page
    .getByRole("menuitem", { name: "Mark as read", exact: true })
    .click()
  await expect(rowActions).toBeEnabled()
  await rowActions.click()
  await expect(
    page.getByRole("menuitem", { name: "Mark as unread", exact: true })
  ).toBeVisible()
  await page.reload()
  await rowActions.click()
  await expect(
    page.getByRole("menuitem", { name: "Mark as unread", exact: true })
  ).toBeVisible()
  await page.keyboard.press("Escape")
  await page.getByRole("tab", { name: "Unread", exact: true }).click()
  await expect(page.getByText(title, { exact: true })).toHaveCount(0)
})
