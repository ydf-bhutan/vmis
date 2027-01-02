import { expect, test } from "@playwright/test"

import {
  accountEmail,
  apiResponse,
  dataFrom,
  requestAs,
  scenarioName,
  signIn,
} from "./support"

test("badge and approved event certificates can be downloaded and verified", async ({
  page,
  browser,
}, info) => {
  const title = scenarioName("E2E Completed service", info)
  const badgeName = scenarioName("E2E recognition badge", info)
  const staff = await signIn(page, info, "staff")
  await page.goto("/dashboard/badge-rules/new")
  const certificateSetting = page.getByRole("switch", {
    name: "Award a certificate when earned",
    exact: true,
  })
  await expect(certificateSetting).not.toBeChecked()
  await page.getByLabel("Badge or Milestone Name *").fill(badgeName)
  await page.getByLabel("Required Threshold *").fill("2")
  await certificateSetting.focus()
  await page.keyboard.press("Space")
  await expect(certificateSetting).toBeChecked()
  const [created] = await Promise.all([
    apiResponse(page, "POST", "/badge-rules"),
    page.getByRole("button", { name: "Add Rule", exact: true }).click(),
  ])
  const badgeRule = await dataFrom<{
    id: string
    award_certificate_when_earned: boolean
  }>(created, 201)
  expect(badgeRule.award_certificate_when_earned).toBe(true)
  await expect(page).toHaveURL(/\/dashboard\/badge-rules$/)
  await page.goto(`/dashboard/badge-rules/${badgeRule.id}/edit`)
  await expect(certificateSetting).toBeChecked()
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

  // The username is the email's local part. The people list never matches email.
  const [candidate] = await dataFrom<{ id: string }[]>(
    await requestAs(
      page.request,
      "GET",
      `/lookups/users?for=event-coordinators&event_id=${event.id}&search=${accountEmail(info, "coordinator").split("@")[0]}`,
      staff
    )
  )
  expect(
    (
      await requestAs(
        page.request,
        "POST",
        `${base}/coordinator-contributions`,
        staff,
        {
          user_id: candidate.id,
          manages_event: true,
        }
      )
    ).ok()
  ).toBe(true)

  const coordinatorContext = await browser.newContext({
    baseURL: info.project.use.baseURL,
  })
  let requestId: string
  try {
    const coordinatorPage = await coordinatorContext.newPage()
    const coordinator = await signIn(coordinatorPage, info, "coordinator")
    await coordinatorPage.goto(`/dashboard${base}`)
    await coordinatorPage
      .getByRole("button", { name: "Request certificates", exact: true })
      .click()
    const dialog = coordinatorPage.getByRole("alertdialog")
    await dialog
      .getByLabel("Why should this event award certificates? *")
      .fill("Recognize verified volunteer service at this event.")
    const [submitted] = await Promise.all([
      apiResponse(coordinatorPage, "POST", `${base}/certificate-requests`),
      dialog
        .getByRole("button", { name: "Submit request", exact: true })
        .click(),
    ])
    const request = await dataFrom<{ id: string }>(submitted)
    requestId = request.id
    await expect(
      coordinatorPage.getByText("Awaiting review", { exact: true })
    ).toBeVisible()
    expect(
      (
        await requestAs(
          coordinatorContext.request,
          "POST",
          `/events/certificate-requests/${requestId}/approve`,
          coordinator,
          {
            recipient_version: "0".repeat(64),
          }
        )
      ).status()
    ).toBe(403)
  } finally {
    await coordinatorContext.close()
  }

  await page.goto("/dashboard/certificate-requests")
  await page
    .getByRole("button", {
      name: `Review certificate request for ${title}`,
      exact: true,
    })
    .click()
  await expect(
    page.getByText("Recognize verified volunteer service at this event.", {
      exact: true,
    })
  ).toBeVisible()
  await page
    .getByRole("button", { name: "Approve and issue", exact: true })
    .click()
  const [approved] = await Promise.all([
    apiResponse(
      page,
      "POST",
      `/events/certificate-requests/${requestId}/approve`
    ),
    page
      .getByRole("alertdialog")
      .getByRole("button", { name: "Approve and issue", exact: true })
      .click(),
  ])
  expect(approved.status()).toBe(200)
  await expect(page.getByText("Issued", { exact: true })).toBeVisible()

  const other = await browser.newContext({ baseURL: info.project.use.baseURL })
  try {
    const volunteerPage = await other.newPage()
    const volunteer = await signIn(volunteerPage, info, "profile")
    const progress = await dataFrom<{
      verified_hours: string
      badges: { id: string; name: string; celebration_pending: boolean }[]
    }>(await requestAs(other.request, "GET", "/me/service-hours", volunteer))
    expect(Number(progress.verified_hours)).toBe(2)
    for (const earned of progress.badges.filter(
      (entry) => entry.celebration_pending
    )) {
      const celebration = volunteerPage.getByRole("dialog", {
        name: "Congratulations!",
      })
      await expect(
        celebration.getByText(earned.name, { exact: true })
      ).toBeVisible()
      const [acknowledged] = await Promise.all([
        apiResponse(
          volunteerPage,
          "POST",
          `/me/service-hours/awards/${earned.id}/celebration`
        ),
        celebration
          .getByRole("button", { name: "Keep going", exact: true })
          .click(),
      ])
      expect(acknowledged.status()).toBe(200)
    }
    const badge = progress.badges.find(({ name }) => name === badgeName)
    if (!badge) throw new Error("The expected badge was not earned.")
    await volunteerPage.goto("/dashboard/volunteer-progress")
    const badgeButton = volunteerPage.getByRole("button", {
      name: `Download certificate for ${badgeName}`,
      exact: true,
    })
    await expect(badgeButton).toBeVisible()
    const [badgePdf, badgeDownload] = await Promise.all([
      apiResponse(
        volunteerPage,
        "GET",
        `/events/certificates/badges/${badge.id}/pdf`
      ),
      volunteerPage.waitForEvent("download"),
      badgeButton.click(),
    ])
    expect(badgePdf.status()).toBe(200)
    expect(badgeDownload.suggestedFilename()).toMatch(/\.pdf$/)
    await volunteerPage.goto(`/dashboard/volunteer-events/${event.id}`)
    const [eventDownload] = await Promise.all([
      volunteerPage.waitForEvent("download"),
      volunteerPage
        .getByRole("button", { name: "Download certificate", exact: true })
        .click(),
    ])
    expect(eventDownload.suggestedFilename()).toMatch(/\.pdf$/)
    const certificate = await dataFrom<{
      certificate_code: string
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
      volunteerPage.getByText(certificate.certificate_code, { exact: true })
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
