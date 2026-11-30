import { readFile } from "node:fs/promises"
import { expect, test } from "@playwright/test"

import {
  apiResponse,
  dataFrom,
  requestAs,
  scenarioName,
  signIn,
} from "./support"

test("staff create a catalog skill while an ordinary account cannot", async ({
  page,
}, info) => {
  const name = scenarioName("Community facilitation", info)
  const viewer = await signIn(page, info, "viewer")
  expect(
    (
      await requestAs(page.request, "POST", "/skills", viewer, { name })
    ).status()
  ).toBe(403)
  await page.context().clearCookies()
  const staff = await signIn(page, info, "staff")
  await page.goto("/dashboard/skills/new")
  await page.getByRole("textbox", { name: "Skill Name" }).fill(name)
  const [created] = await Promise.all([
    apiResponse(page, "POST", "/skills"),
    page.getByRole("button", { name: "Add", exact: true }).click(),
  ])
  const { id } = await dataFrom<{ id: string }>(created, 201)
  await page.goto(`/dashboard/skills/${id}/edit`)
  await expect(page.getByRole("textbox", { name: "Skill Name" })).toHaveValue(
    name
  )
  const saved = await dataFrom<{ name: string }>(
    await requestAs(page.request, "GET", `/skills/${id}`, staff)
  )
  expect(saved.name).toBe(name)
})

test("staff can create a role only after selecting a permission", async ({
  page,
}, info) => {
  const name = scenarioName("E2E reporting reader", info)
  await signIn(page, info, "staff")
  await page.goto("/dashboard/roles-permissions/new")
  await page.getByRole("textbox", { name: "Role Name" }).fill(name)
  const submit = page.getByRole("button", { name: "Create Role", exact: true })
  await submit.click()
  await expect(
    page.getByText("Select at least one permission for this role.")
  ).toBeVisible()
  await page
    .getByRole("textbox", { name: "Search permissions" })
    .fill("reports.view")
  await page
    .getByRole("button", { name: "Select displayed permissions" })
    .click()
  const [created] = await Promise.all([
    apiResponse(page, "POST", "/roles"),
    submit.click(),
  ])
  const { id } = await dataFrom<{ id: string }>(created, 201)
  await page.goto(`/dashboard/roles-permissions/${id}/edit`)
  await expect(page.getByRole("textbox", { name: "Role Name" })).toHaveValue(
    name
  )
})

test("staff can export the event report listing while volunteers cannot open it", async ({
  page,
}, info) => {
  await signIn(page, info, "volunteer")
  await page.goto("/dashboard/reports/events")
  await expect(
    page.getByRole("heading", { name: "You don't have access to this page" })
  ).toBeVisible()
  await page.context().clearCookies()
  await signIn(page, info, "staff")
  await page.goto("/dashboard/reports/events")
  await page.getByRole("button", { name: "Export", exact: true }).click()
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("menuitem", { name: "Export CSV", exact: true }).click(),
  ])
  expect(download.suggestedFilename()).toMatch(/\.csv$/)
  expect(await readFile(await download.path(), "utf8")).toContain(
    "id,name,context,status"
  )
})
