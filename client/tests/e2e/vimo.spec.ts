import { expect, test } from "@playwright/test"

import { apiResponse, requestAs, signIn } from "./support"

test("Vimo docks beside the dashboard and fits smaller screens", async ({
  page,
}, testInfo) => {
  await signIn(page, testInfo, "viewer")
  await page.goto("/dashboard")
  const launcher = page.getByRole("button", { name: "Ask Vimo", exact: true })
  const dashboard = page.locator('[data-slot="dashboard-content"]')
  const header = page.locator('[data-slot="sidebar-inset"] > header')
  const dock = page.getByRole("complementary", { name: "Vimo assistant" })
  const original = await dashboard.boundingBox()
  const headerBefore = await header.boundingBox()
  expect(original).not.toBeNull()

  await launcher.click()
  await expect(dock).toBeVisible()
  await expect(header).toBeVisible()
  const panel = await dock.boundingBox()
  const headerAfter = await header.boundingBox()
  expect(headerAfter?.width).toBe(headerBefore?.width)
  expect(panel!.y).toBeCloseTo(headerAfter!.y + headerAfter!.height, 0)
  await expect(
    dock.getByRole("textbox", { name: "Your message" })
  ).toBeVisible()
  if ((page.viewportSize()?.width ?? 0) >= 1024) {
    const resized = await dashboard.boundingBox()
    expect(resized!.width).toBeLessThan(original!.width)
    expect(resized!.x + resized!.width).toBeLessThanOrEqual(panel!.x + 1)
    const handle = page.getByRole("separator", { name: "Resize Vimo panel" })
    const grip = await handle.boundingBox()
    expect(grip).not.toBeNull()
    const x = grip!.x + grip!.width / 2
    const y = grip!.y + grip!.height / 2
    await page.mouse.move(x, y)
    await page.mouse.down()
    await page.mouse.move(x - 80, y, { steps: 8 })
    await page.mouse.up()
    await expect
      .poll(async () => (await dock.boundingBox())!.width)
      .toBeGreaterThan(panel!.width + 20)
    const draggedWidth = (await dock.boundingBox())!.width
    await handle.focus()
    await page.keyboard.press("ArrowRight")
    await expect
      .poll(async () => (await dock.boundingBox())!.width)
      .toBeLessThan(draggedWidth)
  } else {
    await expect(dashboard).toBeHidden()
    await expect(
      page.getByRole("separator", { name: "Resize Vimo panel" })
    ).toBeHidden()
  }
  await expect
    .poll(() => page.evaluate(() => document.documentElement.scrollWidth))
    .toBe(page.viewportSize()?.width)

  await dock.getByRole("button", { name: "Close Vimo", exact: true }).click()
  await expect(dock).toBeHidden()
  await expect(launcher).toBeFocused()
  expect((await dashboard.boundingBox())?.width).toBe(original?.width)
})

test("Vimo restores saved history for its owner and deletes it on request", async ({
  page,
  browser,
}, testInfo) => {
  await signIn(page, testInfo, "viewer")
  await page.goto("/dashboard/assistant")
  const history = page.getByRole("button", {
    name: "Conversation history",
    exact: true,
  })
  const title = "E2E volunteering conversation"
  const conversations = "/assistant/conversations"
  const [listed] = await Promise.all([
    apiResponse(page, "GET", conversations),
    history.click(),
  ])
  expect(listed.status()).toBe(200)
  const { data } = (await listed.json()) as {
    data: { items: { id: string; title: string }[] }
  }
  const item = data.items.find((entry) => entry.title === title)
  if (!item)
    throw new Error("The owner's conversation was missing from history.")
  const conversation = `${conversations}/${item.id}`
  const search = page.getByRole("searchbox", { name: "Search conversations" })
  await search.fill("no matching title")
  await expect(page.getByText("No chats match your search.")).toBeVisible()
  await search.fill("volunteering")

  const outsider = await browser.newContext({
    baseURL: testInfo.project.use.baseURL,
  })
  try {
    const otherPage = await outsider.newPage()
    const headers = await signIn(otherPage, testInfo, "member")
    const blocked = await requestAs(
      outsider.request,
      "GET",
      `${conversation}/turns`,
      headers
    )
    expect(blocked.status()).toBe(404)
  } finally {
    await outsider.close()
  }

  await page.getByRole("button", { name: title, exact: true }).click()
  await expect(
    page
      .getByRole("log")
      .getByText("Open My Participation to see your volunteering history.")
  ).toBeVisible()
  await page.getByRole("button", { name: "New chat", exact: true }).click()
  await expect(page.getByText("How can I help today?")).toBeVisible()

  await history.click()
  await page.getByRole("button", { name: `Actions for ${title}` }).click()
  await page.getByRole("menuitem", { name: "Rename chat", exact: true }).click()
  const renamedTitle = "Renamed volunteering notes"
  const rename = page.getByRole("dialog", { name: "Rename chat" })
  await rename.getByRole("textbox", { name: "Chat name" }).fill(renamedTitle)
  const [renamed] = await Promise.all([
    apiResponse(page, "PATCH", conversation),
    rename.getByRole("button", { name: "Save name", exact: true }).click(),
  ])
  expect(renamed.status()).toBe(204)
  if (!(await search.isVisible())) await history.click()
  await page
    .getByRole("button", { name: `Actions for ${renamedTitle}` })
    .click()
  await page
    .getByRole("menuitem", { name: "Delete conversation", exact: true })
    .click()
  const [deleted] = await Promise.all([
    apiResponse(page, "DELETE", conversation),
    page
      .getByRole("alertdialog")
      .getByRole("button", { name: "Delete conversation", exact: true })
      .click(),
  ])
  expect(deleted.status()).toBe(204)

  await page.reload()
  await history.click()
  await expect(
    page.getByText("Your conversations will appear here.")
  ).toBeVisible()
})
