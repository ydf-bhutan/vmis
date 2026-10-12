// Browser UI checks with controlled API fixtures; backend integration tests use PostgreSQL.
const assert = require("node:assert/strict")
const path = require("node:path")
const fs = require("node:fs")
const { chromium } = require(
  path.resolve(
    __dirname,
    "../../server/tmp/registration-browser/node_modules/playwright"
  )
)
const web = process.env.CATALOG_TEST_WEB || "http://localhost:3000"
const output = path.resolve(__dirname, "../../server/tmp/event-skill-browser")
const timestamp = "2026-10-08T00:00:00Z"
const uid = (n) => `00000000-0000-4000-8000-${String(n).padStart(12, "0")}`
const envelope = (data) => ({ success: true, message: "OK", data })
const catalogs = {
  "event-types": {
    singular: "Event Type",
    plural: "event types",
    permission: "event_types",
    title: "Event Type Management",
  },
  skills: {
    singular: "Skill",
    plural: "skills",
    permission: "skills",
    title: "Skills Management",
  },
  occupations: {
    singular: "Occupation",
    plural: "occupations",
    permission: "occupations",
    title: "Occupation Management",
  },
}
const grants = ["event_types", "skills", "occupations"].flatMap((kind) =>
  ["read", "create", "update", "deactivate", "delete"].map(
    (action) => `${kind}.${action}`
  )
)
let checks = 0
const errors = []

async function setup(browser, permissions = grants) {
  const context = await browser.newContext({
    viewport: { width: 1440, height: 1000 },
  })
  const state = {
    calls: [],
    failSave: false,
    failStatus: false,
    failDelete: false,
    failList: false,
    records: {},
  }
  for (const kind of Object.keys(catalogs))
    state.records[kind] = Array.from({ length: 12 }, (_, n) => ({
      id: uid(n + 10),
      name: `${catalogs[kind].singular} ${String(n + 1).padStart(2, "0")}`,
      description:
        n === 0
          ? '<script>alert("fixture")</script> Plain text'
          : "A helpful catalog description.",
      is_active: n !== 1,
      created_at: timestamp,
      updated_at: timestamp,
    }))
  await context.route("**/api/v1/**", async (route) => {
    const request = route.request(),
      url = new URL(request.url()),
      p = url.pathname,
      method = request.method()
    const body = request.postDataJSON()
    state.calls.push({ p, method, body, search: url.search })
    const respond = (data, status = 200, meta) =>
      route.fulfill({
        status,
        contentType: "application/json",
        body: JSON.stringify(
          status < 400
            ? { ...envelope(data), ...(meta ? { meta } : {}) }
            : { detail: data }
        ),
      })
    const paginate = (data, page = 1, size = 10) =>
      respond(data.slice((page - 1) * size, page * size), 200, {
        page,
        page_size: size,
        total_items: data.length,
        total_pages: Math.ceil(data.length / size),
        has_next: page * size < data.length,
        has_previous: page > 1,
      })
    if (p.endsWith("/auth/refresh"))
      return respond({
        access_token: "catalog-fixture-token",
        token_type: "bearer",
      })
    if (p.endsWith("/auth/me"))
      return respond({
        id: uid(1),
        email: "catalog-tester@example.test",
        username: "catalog-tester",
        status: "ACTIVE",
        permissions,
      })
    if (
      p.endsWith("/roles") ||
      p.endsWith("/locations/countries") ||
      p.includes("/public/")
    )
      return paginate([])
    if (p.endsWith("/onboarding/options"))
      return respond({ membership_requires_verification: false })
    if (p.endsWith("/organization-types")) return respond([])
    const match = p.match(
      /^\/api\/v1\/(event-types|skills|occupations)(?:\/([^/]+))?(\/status)?$/
    )
    if (!match) return respond("Unknown fixture endpoint", 404)
    const [, kind, id, status] = match,
      rows = state.records[kind]
    const row = rows.find((r) => r.id === id)
    if (method === "GET" && !id) {
      if (state.failList) return respond("Catalog temporarily unavailable", 503)
      let filtered = rows.filter((r) =>
        `${r.name} ${r.description}`
          .toLowerCase()
          .includes((url.searchParams.get("search") || "").toLowerCase())
      )
      if (url.searchParams.has("is_active"))
        filtered = filtered.filter(
          (r) => r.is_active === (url.searchParams.get("is_active") === "true")
        )
      return paginate(filtered, Number(url.searchParams.get("page")), 10)
    }
    if (method === "GET")
      return row ? respond(row) : respond("Record not found", 404)
    if (method === "POST" || method === "PUT") {
      if (state.failSave) return respond("Name already exists", 409)
      const saved =
        method === "POST"
          ? {
              id: uid(99),
              ...body,
              is_active: true,
              created_at: timestamp,
              updated_at: timestamp,
            }
          : Object.assign(row, body)
      if (method === "POST") rows.push(saved)
      return respond(saved, method === "POST" ? 201 : 200)
    }
    if (method === "PATCH" && status) {
      if (state.failStatus) return respond("Status change denied", 403)
      row.is_active = body.is_active
      return respond(row)
    }
    if (method === "DELETE") {
      if (state.failDelete)
        return respond("Record is in use; deactivate it instead", 409)
      state.records[kind] = rows.filter((r) => r.id !== id)
      return respond(null)
    }
    return respond("Unexpected fixture method", 400)
  })
  const page = await context.newPage()
  page.on("pageerror", (e) => errors.push(e.message))
  page.on("console", (m) => {
    if (
      m.type() === "error" &&
      /hydration|hydrated|React error/i.test(m.text())
    )
      errors.push(m.text())
  })
  return { context, page, state }
}

async function main() {
  fs.mkdirSync(output, { recursive: true })
  const browser = await chromium.launch({
    headless: true,
    executablePath: "C:/Program Files/Google/Chrome/Application/chrome.exe",
  })
  try {
    for (const kind of Object.keys(catalogs)) {
      const { context, page, state } = await setup(browser)
      const singular = catalogs[kind].singular
      for (const width of [320, 768, 1440]) {
        await page.setViewportSize({ width, height: 1000 })
        for (const suffix of ["", "/new", `/${uid(10)}/edit`]) {
          await page.goto(`${web}/dashboard/${kind}${suffix}`, {
            waitUntil: "domcontentloaded",
            timeout: 90000,
          })
          await page
            .getByRole("heading", { level: 1 })
            .waitFor({ timeout: 60000 })
          const overflow = await page.evaluate(
            () => document.documentElement.scrollWidth > innerWidth
          )
          assert.equal(
            overflow,
            false,
            `${kind}${suffix} overflows at ${width}`
          )
          if (suffix) assert.equal(await page.locator("textarea").count(), 1)
          await page.screenshot({
            path: path.join(
              output,
              `${kind}-${suffix === "" ? "list" : suffix === "/new" ? "new" : "edit"}-${width}.png`
            ),
          })
          checks++
        }
      }
      await page.goto(`${web}/dashboard/${kind}`)
      await page.getByRole("button", { name: "Go to next page" }).click()
      await page.getByText(`${singular} 11`, { exact: true }).waitFor()
      await page
        .getByRole("textbox", {
          name: `Search ${catalogs[kind].plural}`,
        })
        .fill("12")
      await page.getByText(`${singular} 12`, { exact: true }).waitFor()
      assert.equal(
        await page
          .getByRole("button", { name: "Go to next page" })
          .isDisabled(),
        true
      )
      checks++
      await page
        .getByRole("textbox", {
          name: `Search ${catalogs[kind].plural}`,
        })
        .fill("")
      await page.getByRole("button", { name: "Filters", exact: true }).click()
      await page
        .getByRole("menuitemradio", { name: "Inactive", exact: true })
        .click()
      await page.keyboard.press("Escape")
      await page.getByRole("menu").waitFor({ state: "hidden" })
      await page.getByText(`${singular} 02`, { exact: true }).waitFor()
      assert.equal(await page.locator("tbody tr").count(), 1)
      checks++
      await page.getByRole("button", { name: "Inactive", exact: true }).click()
      await page.getByRole("menuitemradio", { name: "All statuses" }).click()
      await page.keyboard.press("Escape")
      await page.getByRole("menu").waitFor({ state: "hidden" })
      const toggle = page.getByRole("switch", {
        name: `Deactivate ${singular} 01`,
      })
      state.failStatus = true
      await toggle.click()
      await page
        .getByText("Status change denied", { exact: true })
        .first()
        .waitFor()
      assert.equal(await toggle.getAttribute("aria-checked"), "true")
      state.failStatus = false
      await toggle.click()
      await page
        .getByRole("switch", { name: `Activate ${singular} 01` })
        .waitFor()
      checks++
      await page
        .getByRole("button", { name: `Actions for ${singular} 01` })
        .click()
      await page.getByRole("menuitem", { name: "Edit", exact: true }).click()
      await page
        .getByRole("textbox", { name: `${singular} Name` })
        .fill("Renamed from browser")
      await page.getByRole("button", { name: "Save Changes" }).click()
      await page.getByText("Renamed from browser", { exact: true }).waitFor()
      checks++
      await page
        .getByRole("button", { name: `Add ${singular}`, exact: true })
        .click()
      await page.getByRole("button", { name: "Add", exact: true }).click()
      await page
        .getByText(`${singular} name is required.`, { exact: true })
        .waitFor()
      await page
        .getByRole("textbox", { name: `${singular} Name` })
        .fill("Browser created record")
      await page
        .getByRole("textbox", { name: `${singular} Description` })
        .fill("Description from textarea")
      state.failSave = true
      await page.getByRole("button", { name: "Add", exact: true }).click()
      await page
        .getByRole("alert")
        .filter({ hasText: "Name already exists" })
        .waitFor()
      assert.equal(
        await page.locator("textarea").inputValue(),
        "Description from textarea"
      )
      state.failSave = false
      await page.getByRole("button", { name: "Add", exact: true }).click()
      await page
        .getByRole("heading", {
          name: catalogs[kind].title,
          exact: true,
        })
        .waitFor()
      const saved = state.calls.findLast(
        (c) => c.method === "POST" && c.p.endsWith(kind)
      )
      assert.deepEqual(saved.body, {
        name: "Browser created record",
        description: "Description from textarea",
      })
      checks++
      await page
        .getByRole("button", { name: "Actions for Renamed from browser" })
        .click()
      await page.getByRole("menuitem", { name: "Delete", exact: true }).click()
      await page.getByRole("alertdialog").waitFor()
      state.failDelete = true
      await page
        .getByRole("alertdialog")
        .getByRole("button", { name: "Delete", exact: true })
        .click()
      await page.getByRole("alertdialog").getByRole("alert").waitFor()
      state.failDelete = false
      await page
        .getByRole("alertdialog")
        .getByRole("button", { name: "Delete", exact: true })
        .click()
      await page.getByRole("alertdialog").waitFor({ state: "hidden" })
      assert.equal(
        await page.getByText("Renamed from browser", { exact: true }).count(),
        0
      )
      checks++
      await context.close()
      const readOnly = await setup(browser, [
        `${catalogs[kind].permission}.read`,
      ])
      await readOnly.page.goto(`${web}/dashboard/${kind}`)
      await readOnly.page.getByRole("heading", { level: 1 }).waitFor()
      assert.equal(
        await readOnly.page
          .getByRole("button", { name: `Add ${singular}` })
          .count(),
        0
      )
      assert.equal(
        await readOnly.page.getByRole("switch").first().isDisabled(),
        true
      )
      assert.equal(
        await readOnly.page
          .getByRole("button", { name: /Actions for/ })
          .count(),
        0
      )
      await readOnly.page.goto(`${web}/dashboard/${kind}/new`)
      await readOnly.page
        .getByRole("heading", { name: "You don't have access to this page" })
        .waitFor()
      checks++
      await readOnly.context.close()
    }
    assert.deepEqual(errors, [], "Unexpected browser/hydration errors")
    console.log(
      `Catalog browser checks: ${checks} passed. Screenshots: ${output}`
    )
  } finally {
    await browser.close()
  }
}
main().catch((error) => {
  console.error(error)
  process.exitCode = 1
})
