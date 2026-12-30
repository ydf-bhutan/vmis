import {
  expect,
  type APIRequestContext,
  type Locator,
  type Page,
  type TestInfo,
} from "@playwright/test"

export type Actor =
  | "profile"
  | "volunteer"
  | "member"
  | "affiliate"
  | "viewer"
  | "staff"
  | "coordinator"
  | "security"
  | "applicant"
  | "candidate"
  | "minor"
  | "dzongkhag"
  | "trainee"
  | "event-approver"
  | "feedback-manager"
  | "librarian"
  | "account-viewer"

type AuthHeaders = { Authorization: string }

function required(name: string) {
  const value = process.env[name]
  if (!value) throw new Error(`Missing synthetic E2E configuration: ${name}`)
  return value
}

export function api(path: string) {
  return new URL(`/api/v1${path}`, required("VMIS_E2E_API_URL")).href
}

export function runId() {
  return required("VMIS_E2E_RUN_ID")
}

export function scenarioName(name: string, info: TestInfo) {
  return `${name} ${info.project.name} ${runId()}`
}

export function accountEmail(info: TestInfo, actor: Actor) {
  return `e2e-${runId()}-${info.project.name}-${actor}@example.com`
}

export function apiResponse(page: Page, method: string, path: string) {
  const target = api(path)
  return page.waitForResponse(
    (response) =>
      response.url() === target && response.request().method() === method
  )
}

export async function requestAs(
  request: APIRequestContext,
  method: "GET" | "POST" | "PUT" | "PATCH" | "DELETE",
  path: string,
  headers: AuthHeaders,
  data?: object
) {
  try {
    return await request.fetch(api(path), {
      method,
      headers,
      data,
      maxRedirects: 0,
    })
  } catch {
    // Playwright's request error can include Authorization headers.
    throw new Error(`Could not reach the local E2E API for ${method} ${path}.`)
  }
}

export async function dataFrom<T>(
  response: { status(): number; json(): Promise<unknown> },
  status = 200
) {
  expect(response.status()).toBe(status)
  return ((await response.json()) as { data: T }).data
}

export async function fillPassword(
  page: Page,
  label: string | RegExp,
  value = required("VMIS_E2E_FIXTURE_PASSWORD")
) {
  try {
    await page.getByLabel(label, { exact: true }).fill(value)
  } catch {
    throw new Error(`Could not fill the synthetic password in ${label}.`)
  }
}

/** Reload the audit history until the background worker has added a record. */
export async function openAuditHistory(
  page: Page,
  record: Locator,
  search = ""
) {
  await expect(async () => {
    await page.goto("/dashboard/audit-logs")
    await page.getByRole("textbox", { name: "Search audit logs" }).fill(search)
    await expect(record).toBeVisible({ timeout: 5_000 })
  }).toPass({ timeout: 30_000 })
}

export async function signIn(
  page: Page,
  testInfo: TestInfo,
  actor: Actor,
  password?: string
) {
  if (actor === "staff") {
    // Staff earn hours for completed events, so a badge can interrupt any page.
    const celebration = page.getByRole("dialog", { name: "Congratulations!" })
    await page.addLocatorHandler(celebration, async () => {
      await celebration
        .getByRole("button", { name: "Keep going", exact: true })
        .click()
    })
  }
  await page.goto("/login")
  await page
    .getByLabel("Email", { exact: true })
    .fill(accountEmail(testInfo, actor))
  await fillPassword(page, "Password", password)
  const [login] = await Promise.all([
    apiResponse(page, "POST", "/auth/login"),
    page.getByRole("button", { name: "Login", exact: true }).click(),
  ])
  expect(login.status(), `Sign-in for ${actor}`).toBe(200)
  const { data } = (await login.json()) as { data: { access_token: string } }
  if (!data.access_token) throw new Error(`No access token for ${actor}.`)
  await expect(page).toHaveURL(/\/dashboard\/?$/)
  return { Authorization: `Bearer ${data.access_token}` }
}
