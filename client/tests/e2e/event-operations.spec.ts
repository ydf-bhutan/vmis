import { expect, test } from "@playwright/test"

import {
  apiResponse,
  dataFrom,
  requestAs,
  scenarioName,
  signIn,
} from "./support"

test("staff can record attendance, issue a signed certificate, and verify it publicly", async ({
  page,
  browser,
}, info) => {
  const title = scenarioName("E2E Completed service", info)
  const staff = await signIn(page, info, "staff")
  const records = await dataFrom<{ id: string; title: string }[]>(
    await requestAs(
      page.request,
      "GET",
      `/events?search=${encodeURIComponent(title)}`,
      staff
    )
  )
  const event = records.find((record) => record.title === title)
  if (!event) throw new Error("The completed event fixture was missing.")
  const base = `/events/${event.id}`
  const [registration] = await dataFrom<{ id: string }[]>(
    await requestAs(page.request, "GET", `${base}/participants`, staff)
  )
  await page.goto(`/dashboard${base}/participants/${registration.id}`)

  const attendance = page.getByRole("combobox", {
    name: "Attendance for day 1",
  })
  await attendance.click()
  const [marked] = await Promise.all([
    apiResponse(
      page,
      "PATCH",
      `${base}/participants/${registration.id}/attendance`
    ),
    page.getByRole("option", { name: "Present", exact: true }).click(),
  ])
  expect(marked.status()).toBe(200)
  await page.reload()
  await expect(attendance).toContainText("Present")

  await page.goto(`/dashboard${base}`)
  const [issued] = await Promise.all([
    apiResponse(page, "POST", `${base}/certificates/issue`),
    page
      .getByRole("button", { name: "Issue certificates", exact: true })
      .click(),
  ])
  expect(issued.status()).toBe(200)

  const other = await browser.newContext({ baseURL: info.project.use.baseURL })
  try {
    const volunteerPage = await other.newPage()
    const volunteer = await signIn(volunteerPage, info, "profile")
    const progress = await dataFrom<{ verified_hours: string }>(
      await requestAs(other.request, "GET", "/me/service-hours", volunteer)
    )
    expect(Number(progress.verified_hours)).toBe(2)
    const certificate = await dataFrom<{
      certificate_number: string
      verification_url: string
    }>(
      await requestAs(other.request, "GET", `${base}/certificate/me`, volunteer)
    )
    const verificationPath = new URL(certificate.verification_url, page.url())
      .pathname
    expect(verificationPath).toMatch(/^\/verify\//)
    await other.clearCookies()
    await volunteerPage.goto(verificationPath)
    await expect(
      volunteerPage.getByText("Valid certificate", { exact: true })
    ).toBeVisible()
    await expect(
      volunteerPage.getByText(certificate.certificate_number, { exact: true })
    ).toBeVisible()
  } finally {
    await other.close()
  }
})

test("an event draft becomes a discoverable opportunity after staff publish it", async ({
  page,
  browser,
}, info) => {
  const title = scenarioName("E2E event publication", info)
  const staff = await signIn(page, info, "staff")
  const types = await dataFrom<{ id: string; name: string }[]>(
    await requestAs(page.request, "GET", "/event-types", staff)
  )
  const eventType = types.find(({ name }) => name === "E2E Community Service")
  if (!eventType) throw new Error("The event type fixture was missing.")
  const day = 86_400_000
  const today = new Date()
  today.setUTCHours(4, 0, 0, 0)
  const now = today.getTime()
  const event = await dataFrom<{ id: string }>(
    await requestAs(page.request, "POST", "/events", staff, {
      title,
      event_type_id: eventType.id,
      description: "<p>Prepare for community service.</p>",
      start_at: new Date(now + day * 3).toISOString(),
      end_at: new Date(now + day * 3 + 3_600_000).toISOString(),
      registration_closes_at: new Date(now + day * 2).toISOString(),
      participation_format: "VIRTUAL",
      meeting_platform: "GOOGLE_MEET",
      meeting_link: "https://meet.google.com/abc-defg-hij",
      service_hours: 1,
      capacity: 10,
      timezone_name: "UTC",
    }),
    201
  )

  const reader = await browser.newContext({ baseURL: info.project.use.baseURL })
  try {
    const readerPage = await reader.newPage()
    const volunteer = await signIn(readerPage, info, "volunteer")
    const opportunities = `/events/opportunities?search=${encodeURIComponent(title)}`
    expect(
      await dataFrom<unknown[]>(
        await requestAs(reader.request, "GET", opportunities, volunteer)
      )
    ).toEqual([])

    await page.goto("/dashboard/events")
    await page
      .getByRole("button", { name: `Actions for ${title}`, exact: true })
      .click()
    await page
      .getByRole("menuitem", { name: "Publish event", exact: true })
      .click()
    const [published] = await Promise.all([
      apiResponse(page, "POST", `/events/${event.id}/publish`),
      page
        .getByRole("alertdialog")
        .getByRole("button", { name: "Publish event", exact: true })
        .click(),
    ])
    expect(published.status()).toBe(200)
    await readerPage.goto("/dashboard/volunteer-events")
    await expect(
      readerPage.getByRole("heading", { name: title, exact: true })
    ).toBeVisible()
  } finally {
    await reader.close()
  }
})
