// Real qualification management UI against the isolated registration validation API.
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
async function main() {
  const info = await (await fetch(backend + "/__validation/info")).json()
  assert(info.prefix.startsWith("registration-qa-"))
  const login = await fetch(backend + "/api/v1/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      email: info.prefix + "-admin@example.com",
      password: "registration-browser-password-123",
    }),
  })
  assert.equal(login.status, 200)
  const token = (await login.json()).data.access_token
  const browser = await chromium.launch({
    executablePath:
      process.env.CHROME_PATH ||
      "C:/Program Files/Google/Chrome/Application/chrome.exe",
    headless: true,
  })
  try {
    const context = await browser.newContext({
      viewport: { width: 1280, height: 900 },
    })
    const page = await context.newPage()
    const errors = []
    page.on("pageerror", (error) => errors.push(error.message))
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
      const headers = {
        ...route.request().headers(),
        Authorization: "Bearer " + token,
      }
      delete headers.host
      const response = await route.fetch({
        url: backend + url.pathname + url.search,
        headers,
      })
      await route.fulfill({ response })
    })
    let name = "QA browser qualification " + Date.now()
    await page.goto(frontend + "/dashboard/qualifications")
    await page
      .getByRole("button", { name: "Add Qualification", exact: true })
      .click()
    await page.getByLabel("Name *", { exact: true }).fill(name)
    await page
      .getByLabel("Description", { exact: true })
      .fill("Catalog browser validation")
    await page
      .getByRole("button", { name: "Save Qualification", exact: true })
      .click()
    await page
      .getByRole("textbox", { name: "Search qualifications", exact: true })
      .fill(name)
    await page
      .getByRole("button", { name: "Actions for " + name, exact: true })
      .click()
    await page.getByRole("menuitem", { name: "Edit", exact: true }).click()
    name += " renamed"
    await page.getByLabel("Name *", { exact: true }).fill(name)
    await page
      .getByRole("button", { name: "Save Qualification", exact: true })
      .click()
    await page
      .getByRole("button", { name: "Actions for " + name, exact: true })
      .waitFor()
    await page.setViewportSize({ width: 360, height: 800 })
    assert(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth
      )
    )
    await page.setViewportSize({ width: 1280, height: 900 })
    await page.goto(frontend + "/register")
    await page.locator("#qualification").click()
    await page.getByRole("option", { name, exact: true }).waitFor()
    await page.keyboard.press("Escape")
    await page.goto(frontend + "/dashboard/qualifications")
    await page
      .getByRole("textbox", { name: "Search qualifications", exact: true })
      .fill(name)
    await page
      .getByRole("button", { name: "Actions for " + name, exact: true })
      .click()
    await page
      .getByRole("menuitem", { name: "Deactivate", exact: true })
      .click()
    await page
      .getByRole("alertdialog")
      .getByRole("button", { name: "Deactivate", exact: true })
      .click()
    await page.getByRole("alertdialog").waitFor({ state: "hidden" })
    const publicChoices = (
      await (
        await fetch(backend + "/api/v1/public/qualifications?page_size=100")
      ).json()
    ).data
    assert(!publicChoices.some((item) => item.name === name))
    await page.goto(frontend + "/register")
    await page.locator("#qualification").click()
    await page
      .getByRole("option", { name: "Higher secondary education", exact: true })
      .waitFor()
    assert.equal(
      await page.getByRole("option", { name, exact: true }).count(),
      0
    )
    assert.deepEqual(errors, [])
    console.log(
      "Qualification browser: create, rename, deactivate, public registration choices, and 360px layout passed."
    )
  } finally {
    await browser.close()
  }
}
main().catch((error) => {
  console.error(error)
  process.exitCode = 1
})
