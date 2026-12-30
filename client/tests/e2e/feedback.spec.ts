import { readFile } from "node:fs/promises"
import { expect, test, type Page } from "@playwright/test"
import type { FeedbackForm } from "@/features/feedback/types"

import {
  apiResponse,
  api,
  dataFrom,
  requestAs,
  scenarioName,
  signIn,
} from "./support"

function invitationOn(page: Page) {
  return page.getByRole("region", { name: "Share feedback about VMIS" })
}

// A visit counts only after the dashboard has rendered, which can take longer
// than the default wait on a slow runner. A failure prints the whole state.
async function expectVisits(page: Page, key: string, visits: number) {
  await expect
    .poll(
      () =>
        page.evaluate(
          (key) => ({
            ...JSON.parse(localStorage.getItem(key) ?? "{}"),
            now: Date.now(),
            path: location.pathname,
            focused: document.hasFocus(),
          }),
          key
        ),
      { timeout: 45_000 }
    )
    .toMatchObject({ visits })
}

// The heading can show before the session is restored. Leaving then would drop
// the replacement refresh cookie and sign the browser out.
async function revisitDashboard(page: Page) {
  await Promise.all([
    apiResponse(page, "GET", "/auth/me"),
    page.goto("/dashboard/notifications"),
  ])
  await page.getByRole("heading", { name: "Notifications" }).waitFor()
  await page.goto("/dashboard")
}

test("a dashboard rating carries into feedback and reaches the staff CSV export", async ({
  page,
  browser,
}, info) => {
  const comment = scenarioName("Faster event search would help", info)
  await page.emulateMedia({ reducedMotion: "reduce" })
  await page.clock.install()
  const headers = await signIn(page, info, "volunteer")
  const form = await dataFrom<FeedbackForm>(
    await requestAs(page.request, "GET", "/feedback/form", headers)
  )
  const user = await dataFrom<{ id: string }>(
    await requestAs(page.request, "GET", "/auth/me", headers)
  )
  const key = `vmis:feedback-prompt:${user.id}`
  const invitation = invitationOn(page)
  await expectVisits(page, key, 1)
  await page.clock.runFor(31_000)
  await expect(invitation).toHaveCount(0)

  await revisitDashboard(page)
  await expectVisits(page, key, 2)
  await page.clock.runFor(20_000)
  await expect(invitation).toHaveCount(0)
  await page.clock.runFor(12_000)
  await expect(invitation).toBeVisible()
  const card = (await invitation.boundingBox())!
  expect(card.x).toBeGreaterThanOrEqual(0)
  expect(card.x + card.width).toBeLessThanOrEqual(page.viewportSize()!.width)
  expect(card.y).toBeGreaterThan(56)
  expect(
    await invitation.evaluate(
      (element) => getComputedStyle(element).animationName
    )
  ).toBe("none")

  const face = invitation.getByRole("radio", { name: "4 out of 5, Good" })
  await face.press("Space")
  await expect(face).toBeChecked()
  await invitation.getByRole("link", { name: "Tell us more" }).click()
  const overallQuestion = form.questions.find(
    (question) => question.metric_key === "OVERALL"
  )!
  expect(form.questions[0]?.id).toBe(overallQuestion.id)
  expect(overallQuestion.rating_style).toBe("FACES")
  const overall = page.getByRole("radiogroup", {
    name: overallQuestion.prompt,
  })
  const rating = overall.getByRole("radio", { name: "4 out of 5, Good" })
  await expect(rating).toBeChecked()
  for (const question of form.questions.filter(
    (question) => question.is_required && question.id !== overallQuestion.id
  )) {
    await page
      .getByRole("radiogroup", { name: question.prompt })
      .getByRole("radio", { name: "4 out of 5" })
      .press("Space")
  }
  const writtenQuestion = form.questions.find(
    (question) => question.question_type === "TEXT"
  )!
  await page
    .getByRole("textbox", { name: writtenQuestion.prompt })
    .fill(comment)
  await page.route(
    api("/feedback/submissions"),
    async (route) => {
      if (route.request().method() === "POST") {
        await route.fulfill({
          status: 503,
          json: { detail: "Try again shortly." },
        })
      } else {
        await route.continue()
      }
    },
    { times: 1 }
  )
  const [failed] = await Promise.all([
    apiResponse(page, "POST", "/feedback/submissions"),
    page.getByRole("button", { name: "Submit feedback" }).click(),
  ])
  expect(failed.status()).toBe(503)
  await expect(
    page.getByRole("textbox", { name: writtenQuestion.prompt })
  ).toHaveValue(comment)
  const [submitted] = await Promise.all([
    apiResponse(page, "POST", "/feedback/submissions"),
    page.getByRole("button", { name: "Submit feedback" }).click(),
  ])
  const { id } = await dataFrom<{ id: string }>(submitted, 201)
  const payload = submitted.request().postDataJSON()
  expect(payload.request_id).toBe(failed.request().postDataJSON().request_id)
  const duplicate = await requestAs(
    page.request,
    "POST",
    "/feedback/submissions",
    headers,
    payload
  )
  expect((await dataFrom<{ id: string }>(duplicate, 201)).id).toBe(id)
  expect(
    (
      await dataFrom<FeedbackForm>(
        await requestAs(page.request, "GET", "/feedback/form", headers)
      )
    ).has_submitted
  ).toBe(true)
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
    const staff = await signIn(staffPage, info, "staff")
    const response = await dataFrom<{
      answers: { question_id: string; rating_value: number | null }[]
    }>(
      await requestAs(
        other.request,
        "GET",
        `/admin/feedback/submissions/${id}`,
        staff
      )
    )
    expect(response.answers).toContainEqual(
      expect.objectContaining({
        question_id: overallQuestion.id,
        rating_value: 4,
      })
    )
    await staffPage.goto("/dashboard/feedback")
    await staffPage.getByRole("tab", { name: "Manage questions" }).click()
    await expect(
      staffPage.getByRole("img", { name: /five faces/i })
    ).toBeVisible()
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

test("one tab claims the invitation and snoozing it does not affect another account", async ({
  page,
  context,
}, info) => {
  test.slow()
  await page.clock.install()
  await page.goto("/dashboard")
  await expect(page).toHaveURL(/\/login/)
  expect((await page.request.get(api("/feedback/form"))).status()).toBe(401)
  await expect(invitationOn(page)).toHaveCount(0)

  const profile = await signIn(page, info, "profile")
  const { id } = await dataFrom<{ id: string }>(
    await requestAs(page.request, "GET", "/auth/me", profile)
  )
  const key = `vmis:feedback-prompt:${id}`
  await expectVisits(page, key, 1)
  await page.clock.runFor(31_000)
  await revisitDashboard(page)
  await expectVisits(page, key, 2)
  await page.clock.runFor(32_000)
  await expect(invitationOn(page)).toBeVisible()

  const secondTab = await context.newPage()
  const now = await page.evaluate(() => Date.now())
  await secondTab.clock.install({ time: new Date(now) })
  await secondTab.goto("/dashboard")
  await secondTab
    .getByRole("heading", { name: "Dashboard", exact: true })
    .waitFor()
  await secondTab.clock.runFor(33_000)
  await expect(invitationOn(secondTab)).toHaveCount(0)
  await page.bringToFront()
  await invitationOn(page).getByRole("button", { name: "Not now" }).click()
  await expect(invitationOn(page)).toHaveCount(0)

  await expect
    .poll(() =>
      page.evaluate(
        (key) =>
          JSON.parse(localStorage.getItem(key) ?? "{}").snoozedUntil ?? 0,
        key
      )
    )
    .toBeGreaterThanOrEqual(now + 30 * 86_400_000)
  await secondTab.bringToFront()
  await secondTab.clock.setSystemTime(new Date(now + 31 * 60_000))
  await secondTab.reload()
  await secondTab
    .getByRole("heading", { name: "Dashboard", exact: true })
    .waitFor()
  await secondTab.clock.runFor(33_000)
  await expect(invitationOn(secondTab)).toHaveCount(0)
  await secondTab.close()

  await page.bringToFront()
  await context.clearCookies()
  const minor = await signIn(page, info, "minor")
  const { id: otherId } = await dataFrom<{ id: string }>(
    await requestAs(page.request, "GET", "/auth/me", minor)
  )
  const otherKey = `vmis:feedback-prompt:${otherId}`
  await expectVisits(page, otherKey, 1)
  await page.clock.runFor(31_000)
  await revisitDashboard(page)
  await expectVisits(page, otherKey, 2)
  await page.clock.runFor(32_000)
  const invitation = invitationOn(page)
  await invitation
    .getByRole("radio", { name: "3 out of 5, Neutral" })
    .press("Space")
  const [response] = await Promise.all([
    apiResponse(page, "POST", "/feedback/submissions"),
    invitation.getByRole("button", { name: "Send feedback" }).click(),
  ])
  const submitted = await dataFrom<{ answers: { rating_value: number }[] }>(
    response,
    201
  )
  expect(submitted.answers).toHaveLength(1)
  expect(submitted.answers[0]?.rating_value).toBe(3)
  await expect(
    page.getByRole("heading", { name: "Thank you for your feedback" })
  ).toBeVisible()
})
