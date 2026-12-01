import { expect, test } from "@playwright/test"

import {
  apiResponse,
  dataFrom,
  requestAs,
  scenarioName,
  signIn,
} from "./support"

test("guardian consent review clears the minor's eligibility blocker", async ({
  page,
}, info) => {
  const minor = await signIn(page, info, "minor")
  const consent = await dataFrom<{ id: string; status: string }>(
    await requestAs(page.request, "GET", "/me/volunteer-consent", minor)
  )
  expect(consent.status).toBe("PENDING")
  const eligibility = async (headers: typeof minor) =>
    (
      await dataFrom<{
        eligibility: {
          blocking_reasons: string[]
          eligible_for_participation: boolean
        }
      }>(await requestAs(page.request, "GET", "/me/portfolio", headers))
    ).eligibility
  expect((await eligibility(minor)).blocking_reasons).toContain(
    "PARENT_GUARDIAN_CONSENT_NOT_VERIFIED"
  )

  await page.context().clearCookies()
  await signIn(page, info, "staff")
  await page.goto(`/dashboard/volunteer-consents/${consent.id}`)
  await page
    .getByRole("button", { name: "Verify consent", exact: true })
    .click()
  const [verified] = await Promise.all([
    apiResponse(page, "POST", `/admin/volunteer-consents/${consent.id}/verify`),
    page
      .getByRole("alertdialog")
      .getByRole("button", { name: "Verify consent", exact: true })
      .click(),
  ])
  expect(verified.status()).toBe(200)
  expect((await eligibility(minor)).eligible_for_participation).toBe(true)
})

test("coordinator approval reserves the target while PSEA submission is pending", async ({
  page,
}, info) => {
  const candidate = await signIn(page, info, "candidate")
  const [application] = await dataFrom<{ id: string; status: string }[]>(
    await requestAs(
      page.request,
      "GET",
      "/me/coordinator-applications",
      candidate
    )
  )
  expect(application.status).toBe("PENDING")

  await page.context().clearCookies()
  await signIn(page, info, "staff")
  await page.goto(`/dashboard/coordinator-applications/${application.id}`)
  await page
    .getByRole("button", { name: "Approve application", exact: true })
    .click()
  const [approved] = await Promise.all([
    apiResponse(
      page,
      "POST",
      `/admin/coordinator-applications/${application.id}/approve`
    ),
    page
      .getByRole("alertdialog")
      .getByRole("button", { name: "Approve application", exact: true })
      .click(),
  ])
  expect(approved.status()).toBe(200)

  await page.context().clearCookies()
  const updated = await signIn(page, info, "candidate")
  const portfolio = await dataFrom<{
    roles: { code: string }[]
    organization_assignments: { scope_name: string; is_active: boolean }[]
  }>(await requestAs(page.request, "GET", "/me/portfolio", updated))
  expect(portfolio.roles).toContainEqual(
    expect.objectContaining({ code: "USER" })
  )
  expect(
    (
      await requestAs(page.request, "GET", "/coordinator/volunteers", updated)
    ).status()
  ).toBe(200)
  expect(portfolio.organization_assignments).toContainEqual(
    expect.objectContaining({
      scope_name: scenarioName("E2E Appointment School", info),
      is_active: true,
    })
  )
})

test("approval adds a submitted skill to the volunteer profile", async ({
  page,
}, info) => {
  const owner = await signIn(page, info, "profile")
  const [record] = await dataFrom<{ id: string; status: string }[]>(
    await requestAs(page.request, "GET", "/me/portfolio-records", owner)
  )
  expect(record.status).toBe("PENDING")

  await page.context().clearCookies()
  await signIn(page, info, "staff")
  await page.goto(`/dashboard/skills-achievements-review/${record.id}`)
  await page.getByRole("button", { name: "Approve skill", exact: true }).click()
  const [approved] = await Promise.all([
    apiResponse(page, "POST", `/portfolio-records/${record.id}/decision`),
    page
      .getByRole("alertdialog")
      .getByRole("button", { name: "Approve", exact: true })
      .click(),
  ])
  expect(approved.status()).toBe(200)

  await page.context().clearCookies()
  await signIn(page, info, "profile")
  await page.goto("/dashboard/profile")
  await expect(page.getByText("E2E first aid", { exact: true })).toBeVisible()
})
