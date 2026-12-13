import { expect, test } from "@playwright/test"

import { apiResponse, requestAs, runId, signIn } from "./support"

test("eligible volunteers can register and withdraw, with staff-only roster access", async ({
  page,
  browser,
}, testInfo) => {
  const headers = await signIn(page, testInfo, "volunteer")
  await page.goto("/dashboard/volunteer-events")
  const title = `E2E Community Service ${testInfo.project.name} ${runId()}`
  await page
    .getByRole("article")
    .filter({ has: page.getByRole("heading", { name: title, exact: true }) })
    .getByRole("button", { name: "View details", exact: true })
    .click()
  await expect(page).toHaveURL(/\/dashboard\/volunteer-events\/[\da-f-]{36}$/)
  await expect(
    page.getByRole("heading", { name: title, exact: true })
  ).toBeVisible()
  const id = new URL(page.url()).pathname.split("/").at(-1)
  const registrations = `/events/${id}/registrations`
  const roster = `/events/${id}/participants`

  const deniedRoster = await requestAs(page.request, "GET", roster, headers)
  expect(deniedRoster.status()).toBe(403)

  const context = await browser.newContext({
    baseURL: testInfo.project.use.baseURL,
  })
  try {
    const viewerPage = await context.newPage()
    const viewerHeaders = await signIn(viewerPage, testInfo, "viewer")
    const denied = await requestAs(
      context.request,
      "POST",
      registrations,
      viewerHeaders
    )
    expect(denied.status()).toBe(403)
    expect((await denied.json()).detail).toBe(
      "Insufficient permissions: requires registrations.create"
    )
  } finally {
    await context.close()
  }

  const [registered] = await Promise.all([
    apiResponse(page, "POST", registrations),
    page
      .getByRole("button", { name: "Register for event", exact: true })
      .click(),
  ])
  expect(registered.status()).toBe(201)
  const { data: registration } = (await registered.json()) as {
    data: { id: string }
  }

  const staff = await browser.newContext({
    baseURL: testInfo.project.use.baseURL,
  })
  try {
    const staffPage = await staff.newPage()
    const staffHeaders = await signIn(staffPage, testInfo, "staff")
    const staffRoster = await requestAs(
      staff.request,
      "GET",
      roster,
      staffHeaders
    )
    expect(staffRoster.status()).toBe(200)
    expect((await staffRoster.json()).data).toEqual([
      expect.objectContaining({ id: registration.id, status: "REGISTERED" }),
    ])

    await page.reload()
    await page.getByRole("button", { name: "Withdraw", exact: true }).click()
    const dialog = page.getByRole("alertdialog", {
      name: "Withdraw from this event?",
    })
    const confirm = dialog.getByRole("button", {
      name: "Confirm withdrawal",
      exact: true,
    })
    await expect(confirm).toBeDisabled()
    const reason = "I can no longer attend this session."
    await dialog
      .getByRole("textbox", { name: "Reason for withdrawal" })
      .fill(reason)
    const [withdrawn] = await Promise.all([
      apiResponse(page, "DELETE", `${registrations}/me`),
      confirm.click(),
    ])
    expect(withdrawn.status()).toBe(200)

    await page.reload()
    await expect(page.getByText(reason, { exact: true })).toBeVisible()
    const updatedRoster = await requestAs(
      staff.request,
      "GET",
      roster,
      staffHeaders
    )
    expect(updatedRoster.status()).toBe(200)
    expect((await updatedRoster.json()).data).toEqual([
      expect.objectContaining({ id: registration.id, status: "CANCELLED" }),
    ])
  } finally {
    await staff.close()
  }
})
