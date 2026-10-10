// Run only with the explicitly isolated registration_validation_api backend.
const fs = require("node:fs")
const path = require("node:path")
const assert = require("node:assert/strict")
const { chromium } = require(
  path.join(process.env.PLAYWRIGHT_NODE_MODULES, "playwright")
)
const web = process.env.MERGE_TEST_WEB || "http://127.0.0.1:3031"
const api = process.env.MERGE_TEST_API || "http://127.0.0.1:8031"
const out =
  process.env.MERGE_TEST_OUTPUT || path.resolve("../server/tmp/merge-browser")

async function main() {
  const info = await (await fetch(api + "/__validation/info")).json()
  assert(info.prefix.startsWith("registration-qa-"))
  fs.mkdirSync(out, { recursive: true })
  const browser = await chromium.launch({
    executablePath: "C:/Program Files/Google/Chrome/Application/chrome.exe",
    headless: true,
  })
  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 },
  })
  const page = await context.newPage()
  const errors = [],
    routes = []
  page.on("pageerror", (error) => errors.push(error.message))
  async function visit(route) {
    const response = await page.goto(web + route)
    assert.equal(response.status(), 200, route)
    await page.locator("main").last().waitFor()
    routes.push(route)
  }
  try {
    for (const route of [
      "/",
      "/about-us",
      "/resources",
      "/coordinators",
      "/gallery",
      "/join",
      "/register",
      "/apply/cluster-coordinator",
      "/apply/dzongkhag-coordinator",
      "/login",
      "/set-password",
    ]) {
      await visit(route)
      await page.screenshot({
        path: path.join(
          out,
          "route-" + (route.replaceAll("/", "-") || "home") + ".png"
        ),
      })
    }
    for (const width of [320, 768, 1440]) {
      await page.setViewportSize({ width, height: 900 })
      await visit("/")
      await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight))
      assert(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth + 1
        ),
        "Public page overflow at " + width
      )
      await page.screenshot({ path: path.join(out, `landing-${width}.png`) })
    }
    await page.setViewportSize({ width: 1440, height: 900 })
    await visit("/login")
    await page.locator("#email").fill("integration-browser-admin@example.com")
    await page.locator("#password").fill("integration-browser-password-123")
    await page.getByRole("button", { name: "Login", exact: true }).click()
    await page.waitForURL("**/dashboard")
    for (const route of [
      "/dashboard",
      "/dashboard/users",
      "/dashboard/users/new",
      "/dashboard/roles-permissions",
      "/dashboard/resource-categories",
      "/dashboard/resource-categories/new",
      "/dashboard/volunteer-terms",
      "/dashboard/volunteer-terms/new",
      "/dashboard/organization-types",
      "/dashboard/gnh-pillars",
      "/dashboard/sdgs",
      "/dashboard/focus-areas",
      "/dashboard/audit-logs",
    ]) {
      await visit(route)
      await page
        .getByText("Checking your session...", { exact: true })
        .waitFor({ state: "hidden" })
      assert(!page.url().endsWith("/login"), route + " lost authentication")
    }
    // A full reload exercises the shared HttpOnly refresh-cookie session.
    await page.reload()
    await page
      .getByRole("heading", { name: "Audit Logs", exact: true })
      .waitFor()
    await visit("/dashboard/organization-types/new")
    const typeName = "Merge browser type " + Date.now()
    await page.locator("#organization-type-name").fill(typeName)
    await page
      .locator("#organization-type-description")
      .fill("Shared registration and dashboard catalog validation.")
    await page
      .getByRole("button", { name: "Add Organization Type", exact: true })
      .click()
    await page.waitForURL("**/dashboard/organization-types")
    // Public registration catalog must contain the same saved type.
    const publicTypes = await (
      await fetch(api + "/api/v1/organization-types?page_size=100")
    ).json()
    assert(
      publicTypes.data.some((row) => row.name === typeName),
      "Dashboard type did not reach registration"
    )
    await page.screenshot({
      path: path.join(out, "shared-organization-types.png"),
    })
    assert.deepEqual(errors, [], "Uncaught browser errors")
    fs.writeFileSync(
      path.join(out, "merge-results.json"),
      JSON.stringify(
        {
          routes,
          page_errors: errors,
          shared_catalog: true,
          refresh_cookie: true,
        },
        null,
        2
      )
    )
    console.log(
      JSON.stringify({
        passed_routes: routes.length,
        shared_catalog: true,
        refresh_cookie: true,
      })
    )
  } finally {
    await browser.close()
  }
}
main().catch((error) => {
  console.error(error)
  process.exitCode = 1
})
