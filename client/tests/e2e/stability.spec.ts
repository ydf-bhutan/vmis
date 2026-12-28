import { expect, test } from "@playwright/test"
import { runId, signIn } from "./support"

test("the dashboard frame survives session restoration and workspace navigation", async ({
  page,
}, testInfo) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  const header = page.locator('[data-slot="sidebar-inset"] > header')
  const heading = page.getByRole("heading", { name: "Dashboard", exact: true })
  const checked = Promise.withResolvers<void>()
  const restore = Promise.withResolvers<void>()
  await page.route(
    "**/api/v1/auth/me",
    async (route) => {
      checked.resolve()
      await restore.promise
      await route.continue()
    },
    { times: 1 }
  )

  const login = signIn(page, testInfo, "viewer")
  try {
    await checked.promise
    await expect(header).toBeVisible()
    await expect(
      page.getByText("Checking your session…", { exact: true })
    ).toBeAttached()
    const pending = await header.boundingBox()
    const pendingHeader = await header.elementHandle()
    expect(pending?.x).toBeGreaterThan(0)
    restore.resolve()
    await login
    await expect(
      page.getByText("Checking your session…", { exact: true })
    ).toHaveCount(0)
    await expect(heading).toBeVisible()
    expect(await header.boundingBox()).toEqual(pending)
    expect(await pendingHeader?.evaluate((node) => node.isConnected)).toBe(true)

    await page.goto("/dashboard/profile")
    await expect(
      page.getByRole("list", { name: "Workspace navigation" })
    ).toBeVisible()
    await page.getByRole("link", { name: "VMIS Dashboard" }).click()
    await expect(heading).toBeVisible()
    expect(await header.boundingBox()).toEqual(pending)
  } finally {
    restore.resolve()
    await login.catch(() => undefined)
  }
})

test("clearing membership search wins while the old server request is pending", async ({
  page,
}, testInfo) => {
  await signIn(page, testInfo, "affiliate")
  await page.goto("/dashboard/my-organizations")
  const membership = page.getByRole("link", {
    name: `E2E Community School ${runId()}`,
    exact: true,
  })
  await expect(membership).toBeVisible()
  const search = page.getByRole("textbox", {
    name: "Search Organizations / Institutions",
  })
  const requestStarted = Promise.withResolvers<void>()
  const release = Promise.withResolvers<void>()
  const released = Promise.withResolvers<void>()
  await page.route("**/api/v1/me/organizations?**", async (route) => {
    if (
      new URL(route.request().url()).searchParams.get("search") !== "obsolete"
    ) {
      await route.continue()
      return
    }
    requestStarted.resolve()
    await release.promise
    await route.continue().catch(() => undefined)
    released.resolve()
  })
  try {
    await search.fill("obsolete")
    await requestStarted.promise
    await search.clear()
    await expect(search).toBeFocused()
    await expect(membership).toBeVisible()
  } finally {
    release.resolve()
  }
  await released.promise
  await expect(membership).toBeVisible()

  const requestsTab = page.getByRole("tab", {
    name: "Organization / Institution requests",
  })
  await requestsTab.click()
  await expect(page).toHaveURL(/tab=requests/)
  await page.getByRole("tab", { name: "Memberships" }).click()
  await expect(page).not.toHaveURL(/tab=requests/)
  await expect(membership).toBeVisible()

  for (const width of [320, 390, 768, 1024, 1440]) {
    await page.setViewportSize({ width, height: 900 })
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth)
    ).toBe(width)
    await expect(
      page.getByRole("button", { name: "Refresh records" })
    ).toBeVisible()
  }
})
