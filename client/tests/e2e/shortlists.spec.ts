import { readFile } from "node:fs/promises"
import { expect, test } from "@playwright/test"

import {
  apiResponse,
  dataFrom,
  requestAs,
  scenarioName,
  signIn,
} from "./support"

test("automatic shortlist selection persists and its PDF stays private", async ({
  page,
  browser,
}, info) => {
  const name = scenarioName("Community event team", info)
  await signIn(page, info, "staff")
  await page.goto("/dashboard/volunteers/shortlists/new")
  await page
    .getByRole("textbox", { name: "Shortlist name", exact: true })
    .fill(name)
  const [created] = await Promise.all([
    apiResponse(page, "POST", "/volunteer-shortlists"),
    page.getByRole("button", { name: "Create shortlist", exact: true }).click(),
  ])
  const { id } = await dataFrom<{ id: string }>(created, 201)
  await expect(page).toHaveURL(new RegExp(`/shortlists/${id}$`))
  await page.reload()
  await expect(page.getByRole("heading", { name, exact: true })).toBeVisible()
  const shortlist = `/volunteer-shortlists/${id}`
  await page.getByRole("button", { name: "Auto-select", exact: true }).click()
  await page.getByRole("radio", { name: "Rank volunteers" }).click()
  await page.getByLabel("Number of places").fill("2")
  await page.getByLabel("Waitlist limit (optional)").fill("3")
  const [cappedPreview] = await Promise.all([
    apiResponse(page, "POST", `${shortlist}/selection/preview`),
    page
      .getByRole("button", { name: "Preview selection", exact: true })
      .click(),
  ])
  const capped = await dataFrom<{
    eligible_count: number
    selected_count: number
    waitlisted_count: number
  }>(cappedPreview)
  expect(capped.selected_count).toBe(Math.min(2, capped.eligible_count))
  expect(capped.waitlisted_count).toBe(
    Math.min(3, capped.eligible_count - capped.selected_count)
  )
  await expect(
    page.getByText(
      `${capped.eligible_count} eligible, ${capped.selected_count} selected, ${capped.waitlisted_count} waitlisted`
    )
  ).toBeVisible()
  await page.getByRole("button", { name: "Back", exact: true }).last().click()
  await page.getByRole("radio", { name: "Select all eligible" }).click()
  await expect(
    page.getByRole("radio", { name: "Select all eligible" })
  ).toBeChecked()
  const [preview] = await Promise.all([
    apiResponse(page, "POST", `${shortlist}/selection/preview`),
    page
      .getByRole("button", { name: "Preview selection", exact: true })
      .click(),
  ])
  const plan = await dataFrom<{
    eligible_count: number
    selected_count: number
  }>(preview)
  expect(plan.selected_count).toBeGreaterThan(0)
  expect(plan.selected_count).toBe(plan.eligible_count)
  const [applied] = await Promise.all([
    apiResponse(page, "POST", `${shortlist}/selection/apply`),
    page.getByRole("button", { name: "Run selection", exact: true }).click(),
  ])
  expect(applied.status()).toBe(200)
  await page.reload()
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page
      .getByRole("button", {
        name: "Download current shortlist PDF",
        exact: true,
      })
      .click(),
  ])
  expect(
    (await readFile(await download.path())).subarray(0, 5).toString()
  ).toBe("%PDF-")
  const previousFilename = download.suggestedFilename()
  await page
    .getByRole("button", { name: /^Remove / })
    .first()
    .click()
  await page.getByRole("button", { name: "Remove", exact: true }).last().click()
  await expect(
    page.getByText(new RegExp(`^${plan.selected_count - 1} shortlisted`))
  ).toBeVisible()
  const [updatedDownload] = await Promise.all([
    page.waitForEvent("download"),
    page
      .getByRole("button", { name: "Download current shortlist PDF" })
      .click(),
  ])
  expect(updatedDownload.suggestedFilename()).not.toBe(previousFilename)

  const other = await browser.newContext({ baseURL: info.project.use.baseURL })
  try {
    const headers = await signIn(await other.newPage(), info, "volunteer")
    expect(
      (
        await requestAs(
          other.request,
          "GET",
          `${shortlist}/selection/report`,
          headers
        )
      ).status()
    ).toBe(403)
  } finally {
    await other.close()
  }
})
