// Only uses the explicit disposable registration_validation_api helper.
const assert = require("node:assert/strict")
const path = require("node:path")
const { chromium } = require(
  path.join(
    process.env.PLAYWRIGHT_NODE_MODULES ||
      path.resolve(
        __dirname,
        "../../server/tmp/registration-browser/node_modules"
      ),
    "playwright"
  )
)
const backend = process.env.REGISTRATION_TEST_API || "http://127.0.0.1:8031"
const frontend = process.env.REGISTRATION_TEST_WEB || "http://localhost:3000"
const password = "registration-browser-password-123"
async function main() {
  const info = await (await fetch(backend + "/__validation/info")).json()
  assert(info.prefix.startsWith("registration-qa-"))
  async function api(url, token, method = "GET", body, expected = 200) {
    const response = await fetch(backend + "/api/v1" + url, {
      method,
      headers: {
        ...(token ? { Authorization: "Bearer " + token } : {}),
        ...(body ? { "Content-Type": "application/json" } : {}),
      },
      ...(body ? { body: JSON.stringify(body) } : {}),
    })
    const data = await response.json().catch(() => null)
    assert.equal(response.status, expected, JSON.stringify(data))
    return data?.data
  }
  const admin = (
    await api("/auth/login", null, "POST", {
      email: info.prefix + "-admin@example.com",
      password,
    })
  ).access_token
  async function account(label) {
    const username = info.prefix + "-delete-" + label + "-" + Date.now()
    const row = await api(
      "/auth/register",
      null,
      "POST",
      {
        username,
        email: username + "@example.com",
        password,
        first_name: "Deletion",
        last_name: label,
      },
      201
    )
    const token = (
      await api("/auth/login", null, "POST", {
        email: username + "@example.com",
        password,
      })
    ).access_token
    return {
      id: row.id,
      username,
      email: row.email,
      token,
      name: "Deletion " + label,
    }
  }
  const listUser = await account("List"),
    detailUser = await account("Details"),
    readonlyUser = await account("ReadOnly")
  const browser = await chromium.launch({
    executablePath:
      process.env.CHROME_PATH ||
      "C:/Program Files/Google/Chrome/Application/chrome.exe",
    headless: true,
  })
  const errors = [],
    deleteRequests = []
  try {
    async function session(token) {
      const context = await browser.newContext({
        viewport: { width: 1280, height: 900 },
      })
      const page = await context.newPage()
      page.setDefaultTimeout(15000)
      page.on("pageerror", (error) => errors.push(error.message))
      let failOnce = true
      await context.route("**/api/v1/**", async (route) => {
        const url = new URL(route.request().url())
        if (url.pathname === "/api/v1/auth/refresh")
          return route.fulfill({
            contentType: "application/json",
            body: JSON.stringify({
              success: true,
              data: {
                access_token: token,
                token_type: "bearer",
                expires_in: 900,
              },
            }),
          })
        if (route.request().method() === "DELETE") {
          deleteRequests.push(route.request().postDataJSON())
          if (failOnce && url.pathname.endsWith(listUser.id)) {
            failOnce = false
            return route.fulfill({
              status: 503,
              contentType: "application/json",
              body: JSON.stringify({ detail: "Synthetic deletion failure" }),
            })
          }
        }
        const headers = {
          ...route.request().headers(),
          Authorization: "Bearer " + token,
        }
        delete headers.host
        const response = await route.fetch({
          url: backend + url.pathname + url.search,
          headers,
          maxRetries: 2,
          timeout: 10000,
        })
        try {
          await route.fulfill({ response })
        } catch (error) {
          // React Query can cancel an obsolete search while its proxy request is in flight.
          if (!error.message.includes("Route is already handled")) throw error
        }
      })
      return { context, page }
    }
    const adminSession = await session(admin),
      page = adminSession.page
    await page.goto(frontend + "/dashboard/users")
    await page
      .getByRole("textbox", { name: "Search users", exact: true })
      .fill(listUser.email)
    await page
      .getByRole("button", { name: "Delete " + listUser.name, exact: true })
      .click()
    let dialog = page.getByRole("alertdialog")
    await dialog
      .getByLabel("Reason for deletion *", { exact: true })
      .fill("Synthetic browser deletion")
    await dialog
      .getByLabel("Type the user's email to confirm *", { exact: true })
      .fill("wrong@example.com")
    assert(
      await dialog
        .getByRole("button", { name: "Delete User", exact: true })
        .isDisabled()
    )
    await dialog.getByRole("button", { name: "Cancel", exact: true }).click()
    assert.equal(deleteRequests.length, 0)
    await page
      .getByRole("button", { name: "Delete " + listUser.name, exact: true })
      .click()
    dialog = page.getByRole("alertdialog")
    await dialog
      .getByLabel("Reason for deletion *", { exact: true })
      .fill("Synthetic browser deletion")
    await dialog
      .getByLabel("Type the user's email to confirm *", { exact: true })
      .fill(listUser.email)
    await page.setViewportSize({ width: 360, height: 800 })
    assert(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth
      )
    )
    await dialog
      .getByRole("button", { name: "Delete User", exact: true })
      .click()
    await dialog
      .getByRole("alert")
      .filter({ hasText: "Synthetic deletion failure" })
      .waitFor()
    assert.equal(
      await dialog
        .getByLabel("Type the user's email to confirm *", { exact: true })
        .inputValue(),
      listUser.email
    )
    await dialog
      .getByRole("button", { name: "Delete User", exact: true })
      .click()
    await dialog.waitFor({ state: "hidden" })
    await page
      .getByRole("button", { name: "Delete " + listUser.name, exact: true })
      .waitFor({ state: "hidden" })
    await api("/users/" + listUser.id, admin, "GET", undefined, 404)
    await api("/auth/me", listUser.token, "GET", undefined, 401)
    await page.setViewportSize({ width: 1280, height: 900 })
    await page.goto(frontend + "/dashboard/users/" + detailUser.id)
    await page
      .getByRole("button", { name: "Delete " + detailUser.name, exact: true })
      .click()
    dialog = page.getByRole("alertdialog")
    await dialog
      .getByLabel("Reason for deletion *", { exact: true })
      .fill("Synthetic detail deletion")
    await dialog
      .getByLabel("Type the user's email to confirm *", { exact: true })
      .fill(detailUser.email)
    await dialog
      .getByRole("button", { name: "Delete User", exact: true })
      .click()
    await page.waitForURL("**/dashboard/users")
    await api("/users/" + detailUser.id, admin, "GET", undefined, 404)
    const own = await api("/auth/me", admin)
    const managed = await api("/users/" + own.id, admin)
    await page.goto(frontend + "/dashboard/users/" + own.id)
    const ownDelete = page.getByRole("button", {
      name: "Delete " + managed.full_name,
      exact: true,
    })
    await ownDelete.waitFor()
    assert(await ownDelete.isDisabled())
    await page.goto(frontend + "/dashboard/audit-logs")
    await page.getByRole("combobox", { name: "Filter audit action" }).click()
    await page
      .getByRole("option", { name: "User deletions", exact: true })
      .click()
    const searchedAudit = page.waitForResponse((response) => {
      const url = new URL(response.url())
      return (
        url.pathname === "/api/v1/admin/audit-logs" &&
        url.searchParams.get("search") === listUser.email
      )
    })
    await page
      .getByRole("textbox", { name: "Search audit logs" })
      .fill(listUser.email)
    await searchedAudit
    const auditRow = page.getByRole("row").filter({ hasText: listUser.email })
    const auditButton = auditRow.getByRole("button", {
      name: `View audit details for ${listUser.name}: DELETED`,
      exact: true,
    })
    await auditButton.waitFor()
    await auditRow
      .getByText("Synthetic browser deletion", { exact: true })
      .waitFor()
    await page.setViewportSize({ width: 360, height: 800 })
    assert(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth
      )
    )
    const downloadReady = page.waitForEvent("download")
    await page
      .getByRole("button", { name: "Export Page (CSV)", exact: true })
      .click()
    const downloaded = await downloadReady
    const chunks = []
    for await (const chunk of await downloaded.createReadStream())
      chunks.push(chunk)
    const csv = Buffer.concat(chunks).toString("utf8")
    assert(
      csv.includes(listUser.email) &&
        csv.includes("Synthetic browser deletion"),
      "CSV must include the normalized deleted-user email and deletion reason"
    )
    await auditButton.click()
    await page
      .getByRole("heading", { name: "Deletion reason", exact: true })
      .waitFor()
    await page
      .getByText("Synthetic browser deletion", { exact: true })
      .waitFor()
    await page.getByText(listUser.email, { exact: true }).waitFor()
    await page
      .getByText(info.prefix + "-admin@example.com", { exact: true })
      .waitFor()
    assert(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth
      )
    )
    // A user without users.delete sees no delete controls even if the list is rendered.
    console.log(
      "Deletion, retained audit reason/details, CSV and mobile layout checks passed."
    )
    const readonly = await session(readonlyUser.token)
    await readonly.context.route("**/api/v1/users?**", (route) =>
      route.fulfill({
        contentType: "application/json",
        body: JSON.stringify({
          success: true,
          data: [
            {
              ...managed,
              id: readonlyUser.id,
              email: readonlyUser.email,
              full_name: readonlyUser.name,
              roles: [],
            },
          ],
          meta: {
            page: 1,
            page_size: 100,
            total_items: 1,
            total_pages: 1,
            has_next: false,
            has_previous: false,
          },
        }),
      })
    )
    await readonly.page.goto(frontend + "/dashboard/users")
    await readonly.page.getByText(readonlyUser.name, { exact: true }).waitFor()
    assert.equal(
      await readonly.page.getByRole("button", { name: /^Delete / }).count(),
      0
    )
    assert.equal(
      await readonly.page
        .getByRole("link", { name: "Audit Logs", exact: true })
        .count(),
      0
    )
    await readonly.page.goto(frontend + "/dashboard/audit-logs")
    await readonly.page
      .getByRole("alert")
      .filter({ hasText: "You need permission to view audit logs." })
      .waitFor()
    await readonly.context.unrouteAll({ behavior: "ignoreErrors" })
    await readonly.context.close()
    assert.deepEqual(errors, [])
    assert.equal(deleteRequests.length, 3)
    console.log(
      "User deletion browser: deletion safeguards, revoked access, live audit search/filter/details, reason/actor/deleted-user visibility, CSV export, audit permission protection and 360px layouts passed."
    )
  } finally {
    for (const context of browser.contexts()) {
      await context.unrouteAll({ behavior: "ignoreErrors" })
    }
    await browser.close()
  }
}
main().catch((error) => {
  console.error(error)
  process.exitCode = 1
})
