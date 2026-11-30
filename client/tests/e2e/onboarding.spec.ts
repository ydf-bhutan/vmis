import { readFile } from "node:fs/promises"
import { expect, test } from "@playwright/test"

import { apiResponse, dataFrom, requestAs, runId, signIn } from "./support"

test("an applicant sees their pending affiliation become active after staff approval", async ({
  page,
  browser,
}, info) => {
  const applicant = await signIn(page, info, "applicant")
  await page.goto("/dashboard/my-organizations")
  const organization = `E2E Community School ${runId()}`
  const row = page.getByRole("row").filter({ hasText: organization })
  await expect(
    row.getByText("Awaiting approval", { exact: true })
  ).toBeVisible()
  const [membership] = await dataFrom<{ id: string; version: number }[]>(
    await requestAs(
      page.request,
      "GET",
      "/me/organization-memberships?current=true",
      applicant
    )
  )
  const approve = `/coordinator/organization-memberships/${membership.id}/approve`
  expect(
    (
      await requestAs(page.request, "POST", approve, applicant, {
        version: membership.version,
      })
    ).status()
  ).toBe(403)

  const reviewer = await browser.newContext({
    baseURL: info.project.use.baseURL,
  })
  try {
    const staffPage = await reviewer.newPage()
    await signIn(staffPage, info, "staff")
    await staffPage.goto(`/dashboard/organization-memberships/${membership.id}`)
    await staffPage
      .getByRole("button", { name: "Accept membership", exact: true })
      .click()
    const [approved] = await Promise.all([
      apiResponse(staffPage, "POST", approve),
      staffPage
        .getByRole("alertdialog")
        .getByRole("button", { name: "Accept membership", exact: true })
        .click(),
    ])
    expect(approved.status()).toBe(200)
    await staffPage.goto("/dashboard/audit-logs")
    await staffPage
      .getByRole("textbox", { name: "Search audit logs" })
      .fill(membership.id)
    const exportAudit = staffPage.getByRole("button", {
      name: "Export Page (CSV)",
    })
    await expect(
      staffPage.getByRole("row").filter({ hasText: /Approved/i })
    ).toBeVisible()
    const [auditCsv] = await Promise.all([
      staffPage.waitForEvent("download"),
      exportAudit.click(),
    ])
    expect(await readFile(await auditCsv.path(), "utf8")).toContain(
      membership.id
    )
  } finally {
    await reviewer.close()
  }
  await page.reload()
  await expect(row.getByText("Active", { exact: true })).toBeVisible()
})
