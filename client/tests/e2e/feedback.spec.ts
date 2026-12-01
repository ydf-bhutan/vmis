import { readFile } from "node:fs/promises"
import { expect, test } from "@playwright/test"

import {
  apiResponse,
  dataFrom,
  requestAs,
  scenarioName,
  signIn,
} from "./support"

test("feedback submitted by a volunteer reaches staff analytics and the CSV export", async ({
  page,
  browser,
}, info) => {
  const comment = scenarioName("Faster event search would help", info)
  await signIn(page, info, "volunteer")
  await page.goto("/dashboard/feedback")
  const overall = page.getByRole("radiogroup", {
    name: /overall experience using VMIS/i,
  })
  const rating = overall.getByRole("radio", { name: "4 out of 5" })
  await rating.press("Space")
  await expect(rating).toBeChecked()
  await page
    .getByRole("textbox", { name: /What do you like most about VMIS/i })
    .fill(comment)
  const [submitted] = await Promise.all([
    apiResponse(page, "POST", "/feedback/submissions"),
    page.getByRole("button", { name: "Submit feedback" }).click(),
  ])
  const { id } = await dataFrom<{ id: string }>(submitted, 201)
  await expect(
    page.getByRole("heading", { name: "Your feedback", exact: true })
  ).toBeVisible()

  const other = await browser.newContext({ baseURL: info.project.use.baseURL })
  try {
    const staffPage = await other.newPage()
    const otherHeaders = await signIn(staffPage, info, "viewer")
    expect(
      (
        await requestAs(
          other.request,
          "GET",
          `/feedback/submissions/me/${id}`,
          otherHeaders
        )
      ).status()
    ).toBe(404)
    await other.clearCookies()
    await signIn(staffPage, info, "staff")
    await staffPage.goto("/dashboard/feedback")
    await staffPage
      .getByRole("tab", { name: "Individual", exact: true })
      .click()
    await staffPage.getByRole("button", { name: "Export", exact: true }).click()
    const [download] = await Promise.all([
      staffPage.waitForEvent("download"),
      staffPage.getByRole("menuitem", { name: "Export as CSV" }).click(),
    ])
    expect(download.suggestedFilename()).toMatch(/\.csv$/)
    expect(await readFile(await download.path(), "utf8")).toContain(comment)
  } finally {
    await other.close()
  }
})
