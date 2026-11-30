import { expect, test } from "@playwright/test"

import { apiResponse, requestAs, runId, signIn } from "./support"

test("only the member can leave and the membership moves to history", async ({
  page,
  browser,
}, testInfo) => {
  const name = `E2E Community School ${runId()}`
  await signIn(page, testInfo, "member")
  await page.goto("/dashboard/my-organizations")
  const membership = page.getByRole("link", { name, exact: true })
  await expect(membership).toBeVisible()
  const path = await membership.getAttribute("href")
  const id = path?.split("/").at(-1)
  if (!id) throw new Error("The membership link did not contain its ID.")
  const leave = `/me/organization-memberships/${id}/leave`

  const outsider = await browser.newContext({
    baseURL: testInfo.project.use.baseURL,
  })
  try {
    const otherPage = await outsider.newPage()
    const headers = await signIn(otherPage, testInfo, "viewer")
    const denied = await requestAs(outsider.request, "POST", leave, headers)
    expect(denied.status()).toBe(404)
  } finally {
    await outsider.close()
  }

  await page.getByRole("button", { name: `Actions for ${name}` }).click()
  await page
    .getByRole("menuitem", {
      name: "Leave organization / institution",
      exact: true,
    })
    .click()
  const [left] = await Promise.all([
    apiResponse(page, "POST", leave),
    page
      .getByRole("alertdialog")
      .getByRole("button", { name: "Confirm", exact: true })
      .click(),
  ])
  expect(left.status()).toBe(200)
  await expect(membership).toHaveCount(0)

  await page.reload()
  await expect(
    page.getByRole("heading", { name: "No current memberships" })
  ).toBeVisible()
  await page.getByRole("button", { name: /^Membership view:/ }).click()
  await page
    .getByRole("menuitemradio", { name: "Past memberships", exact: true })
    .click()
  const pastRow = page.getByRole("row").filter({ hasText: name })
  await expect(pastRow.getByText("Left", { exact: true })).toBeVisible()
})
