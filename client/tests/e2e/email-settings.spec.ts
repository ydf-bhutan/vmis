import { expect, test } from "@playwright/test"

import { accountEmail, signIn } from "./support"

test("staff understand a failed email and retry it with the keyboard", async ({
  page,
}, info) => {
  await signIn(page, info, "staff")
  await page.goto("/dashboard/email-settings")
  const failed = page.getByRole("region", { name: "Failed emails" })
  const row = failed.getByRole("row").filter({
    hasText: accountEmail(info, "member"),
  })
  await expect(row).toContainText("Member E2E")
  await expect(row).toContainText("Event reminder")
  await expect(row).toContainText("did not accept this person's address")
  await expect(row).not.toContainText("SMTP_")

  // Nothing may be cut off or need sideways scrolling on a phone.
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth
  )
  expect(overflow).toBeLessThanOrEqual(0)

  // Email is off in browser tests, so nothing can be sent.
  const test = page.getByRole("region", { name: "Test email" })
  await expect(test).toContainText(accountEmail(info, "staff"))
  await test.getByRole("button", { name: "Send test email" }).press("Enter")
  await expect(test.getByRole("alert")).toContainText("turned off")

  const retry = row.getByRole("button", {
    name: "Retry event reminder for Member E2E",
  })
  await retry.focus()
  const [response] = await Promise.all([
    page.waitForResponse((result) => result.url().endsWith("/retry")),
    page.keyboard.press("Enter"),
  ])
  expect(response.status()).toBe(200)
  await expect(row).toHaveCount(0)
  await expect(
    failed.getByRole("group", { name: "Failed emails list" })
  ).toBeFocused()
})

test("people without email permissions cannot open the page", async ({
  page,
}, info) => {
  await signIn(page, info, "volunteer")
  const requests: string[] = []
  page.on("request", (request) => {
    if (request.url().includes("/admin/email")) requests.push(request.url())
  })
  await page.goto("/dashboard/email-settings")
  await expect(
    page.getByRole("heading", { name: "You don't have access to this page" })
  ).toBeVisible()
  expect(requests).toEqual([])
})
