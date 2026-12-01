import { expect, test } from "@playwright/test"

import {
  api,
  apiResponse,
  dataFrom,
  requestAs,
  scenarioName,
  signIn,
} from "./support"

test("staff publish an announcement that an ordinary account can read", async ({
  page,
  browser,
}, info) => {
  const title = scenarioName("Programme briefing", info)
  await signIn(page, info, "staff")
  await page.goto("/dashboard/announcements/new")
  await page.getByRole("textbox", { name: "Announcement Title" }).fill(title)
  await page
    .getByRole("textbox", { name: /Announcement Description/ })
    .fill("Bring your volunteering log to the session.")
  const [published] = await Promise.all([
    apiResponse(page, "POST", "/announcements"),
    page.getByRole("button", { name: "Publish Announcement" }).click(),
  ])
  const record = await dataFrom<{ id: string; status: string }>(published, 201)
  expect(record.status).toBe("PUBLISHED")

  const reader = await browser.newContext({ baseURL: info.project.use.baseURL })
  try {
    expect(
      (await reader.request.get(api(`/announcements/${record.id}`))).status()
    ).toBe(401)
    const readPage = await reader.newPage()
    await signIn(readPage, info, "viewer")
    await readPage.goto(`/dashboard/announcements/${record.id}`)
    await expect(
      readPage.getByRole("heading", { name: title, exact: true })
    ).toBeVisible()
    await expect(
      readPage.getByText("Bring your volunteering log to the session.", {
        exact: true,
      })
    ).toBeVisible()
  } finally {
    await reader.close()
  }
})

test("staff approval makes a testimonial public without its private fields", async ({
  page,
  browser,
}, info) => {
  const title = scenarioName("Community clean-up reflection", info)
  const experience = "Our team helped prepare the shared meeting area."
  const lessons = "A private lesson for the programme team."
  const volunteer = await signIn(page, info, "volunteer")
  await page.goto("/dashboard/testimonials/mine")
  await page.getByRole("button", { name: "Submit testimonial" }).click()
  await page.getByRole("textbox", { name: "Testimonial Title" }).fill(title)
  await page
    .getByRole("textbox", { name: "Experience / Description" })
    .fill(experience)
  await page.getByRole("textbox", { name: "Lessons Learned" }).fill(lessons)
  const [submitted] = await Promise.all([
    apiResponse(page, "POST", "/testimonials"),
    page.getByRole("button", { name: "Submit", exact: true }).click(),
  ])
  const { id } = await dataFrom<{ id: string }>(submitted, 201)
  const publish = `/admin/testimonials/${id}/publish`
  expect(
    (await requestAs(page.request, "POST", publish, volunteer, {})).status()
  ).toBe(403)

  const reviewer = await browser.newContext({
    baseURL: info.project.use.baseURL,
  })
  try {
    const publicList = async () =>
      dataFrom<{ id: string; quote: string; role: string }[]>(
        await reviewer.request.get(api("/public/testimonials"))
      )
    expect((await publicList()).some((row) => row.id === id)).toBe(false)
    const staffPage = await reviewer.newPage()
    await signIn(staffPage, info, "staff")
    await staffPage.goto(`/dashboard/testimonials/${id}`)
    const [published] = await Promise.all([
      apiResponse(staffPage, "POST", publish),
      staffPage.getByRole("button", { name: "Publish", exact: true }).click(),
    ])
    expect(published.status()).toBe(200)
    await reviewer.clearCookies()
    const record = (await publicList()).find((row) => row.id === id)
    expect(record).toMatchObject({ quote: experience, role: "Volunteer" })
    expect(JSON.stringify(record)).not.toContain(lessons)
    expect(record).not.toHaveProperty("email")
  } finally {
    await reviewer.close()
  }
})
