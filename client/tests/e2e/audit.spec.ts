import { expect, test } from "@playwright/test"

import {
  accountEmail,
  apiResponse,
  openAuditHistory,
  requestAs,
  signIn,
} from "./support"

test("staff preview retention, save a schedule, and inspect a recorded sign-in", async ({
  page,
}, info) => {
  const staff = await signIn(page, info, "staff")
  const endpoint = "/admin/audit-log-settings"
  await page.goto("/dashboard/audit-log-settings")
  await expect(
    page.getByRole("heading", { name: "Audit Log Settings" })
  ).toBeVisible()
  await expect(page.getByText("Paused", { exact: true })).toBeVisible()
  await page
    .getByRole("switch", { name: "Enable scheduled deletion" })
    .press("Space")
  await page.getByRole("button", { name: "Preview cleanup" }).click()
  await expect(
    page.getByText(/audit records are currently eligible/)
  ).toBeVisible()
  const [saved] = await Promise.all([
    apiResponse(page, "PUT", endpoint),
    page.getByRole("button", { name: "Confirm and save" }).click(),
  ])
  expect(saved.status()).toBe(200)
  await page.reload()
  await expect(page.getByText("Enabled", { exact: true })).toBeVisible()
  await expect(page.getByText(/UTC$/).first()).toBeVisible()
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth)
  ).toBeLessThanOrEqual(
    await page.evaluate(() => document.documentElement.clientWidth)
  )
  await page
    .getByRole("switch", { name: "Enable scheduled deletion" })
    .press("Space")
  const [paused] = await Promise.all([
    apiResponse(page, "PUT", endpoint),
    page.getByRole("button", { name: "Save settings" }).click(),
  ])
  expect(paused.status()).toBe(200)

  const retentionUpdate = page
    .getByRole("button", {
      name: "View audit event: AUDIT_RETENTION_UPDATED",
      exact: true,
    })
    .first()
  await openAuditHistory(page, retentionUpdate)
  await retentionUpdate.click()
  const updatedPolicy = page.getByRole("region", {
    name: "Recorded changes",
    exact: true,
  })
  const enabledChange = updatedPolicy
    .getByRole("row")
    .filter({ hasText: /enabled/i })
  await expect(enabledChange).toContainText("Yes")
  await expect(enabledChange).toContainText("No")
  await page.getByRole("button", { name: "Back to audit logs" }).click()
  await page
    .getByRole("button", { name: "Filters", exact: true })
    .press("Enter")
  const filterForm = page.getByRole("form", { name: "Audit log filters" })
  await expect(
    filterForm.getByRole("combobox", { name: "Outcome" })
  ).toContainText("All outcomes")
  await filterForm.getByLabel("Action", { exact: true }).fill("SIGN_IN")
  await filterForm.getByRole("button", { name: "Apply filters" }).click()
  await expect(filterForm).toBeHidden()
  await expect(page.getByRole("button", { name: "Filters (1)" })).toBeFocused()
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth)
  ).toBeLessThanOrEqual(
    await page.evaluate(() => document.documentElement.clientWidth)
  )
  await page
    .getByRole("textbox", { name: "Search audit logs" })
    .fill(accountEmail(info, "staff"))
  await page
    .getByRole("button", { name: "View audit event: SIGN_IN", exact: true })
    .first()
    .click()
  await expect(
    page.getByRole("heading", { name: "Audit Event Details" })
  ).toBeVisible()
  for (const section of ["Actor", "Target"]) {
    await expect(
      page
        .getByRole("region", { name: section, exact: true })
        .getByText(accountEmail(info, "staff"), { exact: true })
    ).toBeVisible()
  }
  await expect(page.getByText("succeeded", { exact: true })).toBeVisible()
  await expect(
    page.getByText("Request or job ID", { exact: true })
  ).toBeVisible()
  expect((await requestAs(page.request, "GET", endpoint, staff)).status()).toBe(
    200
  )
})

test("volunteers cannot access audit settings, logs, or exports", async ({
  page,
}, info) => {
  const account = await signIn(page, info, "volunteer")
  for (const path of [
    "/admin/audit-log-settings",
    "/admin/audit-logs",
    "/admin/audit-logs/export",
  ]) {
    expect((await requestAs(page.request, "GET", path, account)).status()).toBe(
      403
    )
  }
  await page.goto("/dashboard/audit-log-settings")
  await expect(
    page.getByRole("switch", { name: "Enable scheduled deletion" })
  ).toHaveCount(0)
})
