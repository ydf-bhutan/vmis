import { mkdir } from "node:fs/promises"
import { dirname, resolve } from "node:path"

import { expect, test, type Page } from "@playwright/test"

import { signIn } from "./support"

const screenshotRoot = resolve("test-results/reports")

async function capture(page: Page, name: string) {
  const path = resolve(screenshotRoot, name)
  await mkdir(dirname(path), { recursive: true })
  await page.screenshot({ path, fullPage: true })
}

async function openReports(page: Page) {
  await page.getByRole("button", { name: "Reports" }).click()
  await expect(
    page.getByRole("link", { name: /Reports? Overview/ })
  ).toBeVisible()
}

test("Admin reports show volunteer gender distribution", async ({
  page,
}, info) => {
  await signIn(page, info, "staff")
  await openReports(page)
  await page.getByRole("link", { name: "Report Overview" }).click()
  await expect(page.getByText("Volunteer gender distribution")).toBeVisible()
  await expect(page.getByText("Male volunteers")).toBeVisible()
  await expect(page.getByText("Female volunteers")).toBeVisible()
  await expect(page.getByText("Gender-wise participation trend")).toBeVisible()
  await capture(page, "admin-reports.png")
})

test("Cluster Coordinator sees Overview and My Reports", async ({
  page,
}, info) => {
  await signIn(page, info, "cluster")
  await openReports(page)
  await expect(page.getByRole("link", { name: "My Reports" })).toBeVisible()
  await page.getByRole("link", { name: "Report Overview" }).click()
  await expect(page.getByText("Verified participation by gender")).toBeVisible()
  await capture(page, "cluster-reports.png")
})

test("Dzongkhag Coordinator sees all scoped report workflows", async ({
  page,
}, info) => {
  await signIn(page, info, "dzongkhag")
  await openReports(page)
  await expect(
    page.getByRole("link", { name: "Cluster Reports" })
  ).toBeVisible()
  await expect(page.getByRole("link", { name: "My Reports" })).toBeVisible()
  await page.getByRole("link", { name: "Reports Overview" }).click()
  await expect(page.getByRole("tab", { name: "System Report" })).toBeVisible()
  await expect(
    page.getByRole("tab", { name: "Cumulative Cluster Report" })
  ).toBeVisible()
  await capture(page, "dzongkhag-reports.png")
})
