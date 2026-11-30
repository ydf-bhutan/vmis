import { expect, test } from "@playwright/test"

import { apiResponse, requestAs, signIn } from "./support"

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

  await history.click()
  await page.getByRole("button", { name: `Actions for ${title}` }).click()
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
