// Browser fixtures exercise UI behavior; PostgreSQL/storage verification lives in backend tests.
const assert = require("node:assert/strict")
const path = require("node:path")
const fs = require("node:fs")
const { chromium } = require(
  path.resolve(
    __dirname,
    "../../server/tmp/registration-browser/node_modules/playwright"
  )
)
const web = process.env.BADGE_TEST_WEB || "http://localhost:3000"
const output = path.resolve(__dirname, "../../server/tmp/badge-browser")
const stamp = "2026-10-08T04:00:00Z"
const uid = (n) => `00000000-0000-4000-8000-${String(n).padStart(12, "0")}`
const envelope = (data) => ({ success: true, message: "OK", data })
const grants = ["read", "create", "update", "deactivate", "delete"]
  .map((p) => `badge_rules.${p}`)
  .concat(["files.upload", "files.view_own", "files.delete_own"])
const png = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVQIHWP4z8DwHwAFgAI/ScLbtAAAAABJRU5ErkJggg==",
  "base64"
)
const options = {
  eligible_user_types: [
    { value: "VOLUNTEER", label: "Volunteer" },
    { value: "COORDINATOR", label: "Coordinator" },
    { value: "BOTH", label: "Volunteer and coordinator" },
  ],
  measurement_types: [
    {
      value: "VERIFIED_VOLUNTEER_HOURS",
      label: "Verified Volunteer Hours",
      unit: "hours",
    },
    {
      value: "COORDINATOR_SERVICE_YEARS",
      label: "Coordinator Service",
      unit: "years",
    },
    {
      value: "VERIFIED_ACHIEVEMENT",
      label: "Verified Achievement",
      unit: null,
    },
  ],
  award_methods: [
    { value: "AUTOMATIC", label: "Automatic" },
    { value: "MANUAL", label: "Manual" },
  ],
  artwork: {
    purpose: "BADGE_ARTWORK",
    max_size_bytes: 10 * 1024 * 1024,
    mime_types: ["image/png", "image/svg+xml"],
  },
}
let checks = 0
const errors = []
async function setup(browser, permissions = grants) {
  const context = await browser.newContext({
    viewport: { width: 1440, height: 1000 },
  })
  const state = {
    failSave: false,
    failStatus: false,
    failDelete: false,
    failList: false,
    calls: [],
    records: [],
  }
  state.records = Array.from({ length: 12 }, (_, i) => ({
    id: uid(i + 10),
    recognition_level_id: uid(i + 100),
    code: `BADGE_${i}`,
    name:
      i === 0 ? "Bronze Volunteer" : `Rule ${String(i + 1).padStart(2, "0")}`,
    description: "A plain text milestone description.",
    badge_file_id: null,
    display_order: 0,
    eligible_user_type: i === 1 ? "COORDINATOR" : "VOLUNTEER",
    measurement_type:
      i === 1 ? "COORDINATOR_SERVICE_YEARS" : "VERIFIED_VOLUNTEER_HOURS",
    threshold_value: i === 1 ? "1" : "100",
    award_method: "AUTOMATIC",
    effective_at: stamp,
    expires_at: null,
    is_active: i !== 1,
    created_at: stamp,
    updated_at: stamp,
  }))
  await context.route("https://storage.test/**", (route) => {
    if (route.request().method() === "PUT") {
      assert(!route.request().headers().authorization)
      assert(!route.request().headers().cookie)
    }
    return route.fulfill({
      status: 200,
      contentType: "image/png",
      body: png,
      headers: { ETag: '"abc123"' },
    })
  })
  await context.route("**/api/v1/**", async (route) => {
    const req = route.request(),
      url = new URL(req.url()),
      p = url.pathname,
      method = req.method(),
      body = req.postDataJSON()
    state.calls.push({ p, method, body, query: url.search })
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
    const list = (rows, page = 1, size = 10) =>
      respond(rows.slice((page - 1) * size, page * size), 200, {
        page,
        page_size: size,
        total_items: rows.length,
        total_pages: Math.ceil(rows.length / size),
        has_next: page * size < rows.length,
        has_previous: page > 1,
      })
    if (p.endsWith("/auth/refresh"))
      return respond({
        access_token: "badge-fixture-token",
        token_type: "bearer",
      })
    if (p.endsWith("/auth/me"))
      return respond({
        id: uid(1),
        username: "badge-tester",
        email: "badge-tester@example.test",
        status: "ACTIVE",
        permissions,
      })
    if (
      p.endsWith("/roles") ||
      p.endsWith("/locations/countries") ||
      p.includes("/public/")
    )
      return list([])
    if (p.endsWith("/organization-types")) return respond([])
    if (p.endsWith("/onboarding/options"))
      return respond({ membership_requires_verification: false })
    if (p === "/api/v1/files/uploads")
      return respond(
        {
          file_id: uid(500),
          upload_session_id: uid(501),
          upload_type: "SINGLE",
          upload_url: "https://storage.test/upload",
          required_headers: {
            "Content-Type": "image/png",
            "x-amz-meta-file-id": uid(500),
          },
          part_size_bytes: null,
          total_parts: null,
        },
        201
      )
    if (p === `/api/v1/files/uploads/${uid(501)}/complete`)
      return respond({ id: uid(500), status: "READY" })
    if (p.startsWith("/api/v1/files/")) return respond(null)
    if (p === "/api/v1/badge-rules/options") return respond(options)
    const match = p.match(
      /^\/api\/v1\/badge-rules(?:\/([^/]+))?(\/(?:status|artwork-url))?$/
    )
    if (!match) return respond("Unknown fixture request", 404)
    const [, id, action] = match,
      row = state.records.find((r) => r.id === id)
    if (method === "GET" && !id) {
      if (state.failList) return respond("Rules temporarily unavailable", 503)
      let rows = state.records.filter((r) =>
        `${r.name} ${r.description}`
          .toLowerCase()
          .includes((url.searchParams.get("search") || "").toLowerCase())
      )
      const mapped = {
        is_active: "is_active",
        eligible_user_type: "eligible_user_type",
        measurement_type: "measurement_type",
        award_method: "award_method",
      }
      for (const [key, field] of Object.entries(mapped))
        if (url.searchParams.has(key))
          rows = rows.filter(
            (r) => String(r[field]) === url.searchParams.get(key)
          )
      return list(rows, Number(url.searchParams.get("page")), 10)
    }
    if (method === "GET" && action === "/artwork-url")
      return respond(
        row?.badge_file_id
          ? {
              file_id: row.badge_file_id,
              download_url: "https://storage.test/artwork",
              expires_at: "2099-01-01T00:00:00Z",
            }
          : null
      )
    if (method === "GET")
      return row ? respond(row) : respond("Badge rule not found", 404)
    if (method === "POST" || method === "PUT") {
      if (state.failSave) return respond("Badge name already exists", 409)
      const saved =
        method === "POST"
          ? {
              id: uid(99),
              recognition_level_id: uid(199),
              code: "BADGE_new",
              is_active: true,
              created_at: stamp,
              updated_at: stamp,
              ...body,
            }
          : Object.assign(row, body)
      if (method === "POST") state.records.push(saved)
      return respond(saved, method === "POST" ? 201 : 200)
    }
    if (method === "PATCH") {
      if (state.failStatus) return respond("Status change denied", 403)
      row.is_active = body.is_active
      return respond(row)
    }
    if (method === "DELETE") {
      if (state.failDelete)
        return respond("This badge is in use; deactivate it instead", 409)
      state.records = state.records.filter((r) => r.id !== id)
      return respond(null)
    }
  })
  const page = await context.newPage()
  page.on("pageerror", (error) => errors.push(error.message))
  page.on("console", (m) => {
    if (
      m.type() === "error" &&
      /hydration|hydrated|React error/i.test(m.text())
    )
      errors.push(m.text())
  })
  return { context, page, state }
}
async function choose(page, label, option) {
  await page.getByRole("combobox", { name: label, exact: true }).click()
  await page.getByRole("option", { name: option, exact: true }).click()
}
async function main() {
  fs.mkdirSync(output, { recursive: true })
  const browser = await chromium.launch({
    headless: true,
    executablePath: "C:/Program Files/Google/Chrome/Application/chrome.exe",
  })
  try {
    const { context, page, state } = await setup(browser)
    for (const width of [320, 768, 1440]) {
      await page.setViewportSize({ width, height: 1100 })
      for (const suffix of ["", "/new", `/${uid(10)}/edit`]) {
        await page.goto(`${web}/dashboard/badge-rules${suffix}`, {
          waitUntil: "domcontentloaded",
          timeout: 90000,
        })
        await page
          .getByRole("heading", { level: 1 })
          .waitFor({ timeout: 60000 })
        if (suffix) {
          await page.locator("textarea").waitFor()
          assert.equal(await page.locator("input[type=file]").count(), 1)
          assert.equal(
            await page
              .getByRole("combobox", { name: "Status", exact: true })
              .count(),
            suffix === "/new" ? 0 : 1
          )
        } else await page.locator("tbody tr").first().waitFor()
        const overflow = await page.evaluate(
          () => document.documentElement.scrollWidth > innerWidth
        )
        if (overflow) {
          console.log(
            await page.evaluate(() =>
              Array.from(document.querySelectorAll("body *"))
                .map((e) => ({
                  tag: e.tagName,
                  id: e.id,
                  class: e.className?.toString(),
                  left: e.getBoundingClientRect().left,
                  right: e.getBoundingClientRect().right,
                  width: e.getBoundingClientRect().width,
                }))
                .filter((e) => e.right > innerWidth + 1 && e.width > 1)
                .slice(-20)
            )
          )
          await page.screenshot({
            path: path.join(output, "overflow.png"),
            fullPage: true,
          })
        }
        assert.equal(overflow, false, `${suffix} overflow at ${width}`)
        await page.screenshot({
          path: path.join(
            output,
            `${suffix ? (suffix === "/new" ? "new" : "edit") : "list"}-${width}.png`
          ),
          fullPage: true,
        })
        checks++
      }
    }
    await page.goto(`${web}/dashboard/badge-rules`)
    await page.getByRole("button", { name: "Go to next page" }).click()
    await page.getByText("Rule 11", { exact: true }).waitFor()
    await page.getByRole("textbox", { name: "Search rules" }).fill("12")
    await page.getByText("Rule 12", { exact: true }).waitFor()
    assert.equal(
      await page.getByRole("button", { name: "Go to next page" }).isDisabled(),
      true
    )
    checks++
    await page.getByRole("textbox", { name: "Search rules" }).fill("")
    await page.getByRole("button", { name: "Filters", exact: true }).click()
    await choose(page, "Status", "Inactive")
    await page.getByText("Rule 02", { exact: true }).waitFor()
    await page.waitForFunction(
      () => document.querySelectorAll("tbody tr").length === 1
    )
    assert.equal(await page.locator("tbody tr").count(), 1)
    await page.getByRole("button", { name: "Reset filters" }).click()
    await page.getByText("Bronze Volunteer", { exact: true }).waitFor()
    checks++
    const toggle = page.getByRole("switch", {
      name: "Deactivate Bronze Volunteer",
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
      .getByRole("switch", { name: "Activate Bronze Volunteer" })
      .waitFor()
    checks++
    await page.getByRole("button", { name: "Add Rule", exact: true }).click()
    await page.locator("textarea").waitFor()
    await page.getByRole("button", { name: "Add Rule", exact: true }).click()
    await page
      .getByText("Badge or milestone name is required.", { exact: true })
      .waitFor()
    await page
      .getByRole("textbox", { name: /Badge or Milestone Name/ })
      .fill("Browser Badge")
    await page
      .getByRole("textbox", { name: "Badge or Milestone Description" })
      .fill("Textarea description")
    await page
      .getByRole("spinbutton", { name: /Required Threshold/ })
      .fill("100")
    await page.locator("input[type=file]").setInputFiles({
      name: "bad.txt",
      mimeType: "text/plain",
      buffer: Buffer.from("invalid"),
    })
    await page.getByText("Choose a PNG or SVG file.", { exact: true }).waitFor()
    await page
      .locator("input[type=file]")
      .setInputFiles({ name: "badge.png", mimeType: "image/png", buffer: png })
    state.failSave = true
    await page.getByRole("button", { name: "Add Rule", exact: true }).click()
    await page
      .getByRole("alert")
      .filter({ hasText: "Badge name already exists" })
      .waitFor()
    assert.equal(
      await page.locator("textarea").inputValue(),
      "Textarea description"
    )
    state.failSave = false
    await page.getByRole("button", { name: "Add Rule", exact: true }).click()
    await page
      .getByRole("heading", {
        name: "Badge and Milestone Rule Management",
        exact: true,
      })
      .waitFor()
    assert.equal(
      state.calls.filter((c) => c.p === "/api/v1/files/uploads").length,
      1
    )
    const created = state.calls.findLast(
      (c) => c.p === "/api/v1/badge-rules" && c.method === "POST"
    ).body
    assert.equal(created.badge_file_id, uid(500))
    assert.equal(created.threshold_value, "100")
    assert.equal(created.description, "Textarea description")
    assert(created.effective_at.endsWith("Z"))
    assert.equal(Object.hasOwn(created, "is_active"), false)
    assert.equal(
      state.records.find((row) => row.name === "Browser Badge").is_active,
      true
    )
    checks++
    await page
      .getByRole("button", { name: "Actions for Bronze Volunteer" })
      .click()
    await page.getByRole("menuitem", { name: "Edit", exact: true }).click()
    await choose(page, "Measurement Type", "Coordinator Service")
    assert.match(
      await page
        .getByRole("combobox", { name: "Eligible User Type", exact: true })
        .innerText(),
      /Coordinator/
    )
    await choose(page, "Measurement Type", "Verified Achievement")
    assert.equal(
      await page
        .getByRole("spinbutton", { name: "Required Threshold", exact: true })
        .isDisabled(),
      true
    )
    assert.match(
      await page
        .getByRole("combobox", { name: "Award Method", exact: true })
        .innerText(),
      /Manual/
    )
    await page.getByRole("button", { name: "Save Changes" }).click()
    await page
      .getByRole("heading", {
        name: "Badge and Milestone Rule Management",
        exact: true,
      })
      .waitFor()
    const edited = state.calls.findLast((c) => c.method === "PUT").body
    assert.equal(edited.threshold_value, null)
    assert.equal(edited.award_method, "MANUAL")
    assert.equal(Object.hasOwn(edited, "is_active"), false)
    assert.equal(
      state.records.find((row) => row.name === "Bronze Volunteer").is_active,
      false
    )
    checks++
    await page
      .getByRole("button", { name: "Actions for Bronze Volunteer" })
      .click()
    await page.getByRole("menuitem", { name: "Edit", exact: true }).click()
    await choose(page, "Status", "Active")
    await page.getByRole("button", { name: "Save Changes" }).click()
    await page
      .getByRole("heading", {
        name: "Badge and Milestone Rule Management",
        exact: true,
      })
      .waitFor()
    assert.equal(
      state.calls.findLast((call) => call.method === "PUT").body.is_active,
      true
    )
    assert.equal(
      state.records.find((row) => row.name === "Bronze Volunteer").is_active,
      true
    )
    checks++
    await page
      .getByRole("button", { name: "Actions for Bronze Volunteer" })
      .click()
    await page.getByRole("menuitem", { name: "Edit", exact: true }).click()
    await page
      .getByRole("textbox", { name: "Badge or Milestone Description" })
      .fill("Updated while another administrator pauses the rule")
    state.records.find((row) => row.name === "Bronze Volunteer").is_active =
      false
    // Age the application's 30-second query cache before simulating tab refocus.
    // Fixed Date leaves native timers and select animations running normally.
    await page.clock.setFixedTime(Date.now() + 31_000)
    await Promise.all([
      page.waitForResponse(
        (response) =>
          new URL(response.url()).pathname ===
            `/api/v1/badge-rules/${uid(10)}` &&
          response.request().method() === "GET"
      ),
      page.evaluate(() => {
        Object.defineProperty(document, "visibilityState", {
          configurable: true,
          get: () => "hidden",
        })
        window.dispatchEvent(new Event("visibilitychange"))
        Object.defineProperty(document, "visibilityState", {
          configurable: true,
          get: () => "visible",
        })
        window.dispatchEvent(new Event("visibilitychange"))
      }),
    ])
    await page
      .getByRole("combobox", { name: "Status", exact: true })
      .filter({ hasText: "Inactive" })
      .waitFor()
    await page.getByRole("button", { name: "Save Changes" }).click()
    await page
      .getByRole("heading", {
        name: "Badge and Milestone Rule Management",
        exact: true,
      })
      .waitFor()
    assert.equal(
      Object.hasOwn(
        state.calls.findLast((call) => call.method === "PUT").body,
        "is_active"
      ),
      false
    )
    assert.equal(
      state.records.find((row) => row.name === "Bronze Volunteer").is_active,
      false
    )
    checks++
    await page
      .getByRole("button", { name: "Actions for Bronze Volunteer" })
      .click()
    await page.getByRole("menuitem", { name: "Delete", exact: true }).click()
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
      await page.getByText("Bronze Volunteer", { exact: true }).count(),
      0
    )
    checks++
    await context.close()
    const readOnly = await setup(browser, ["badge_rules.read"])
    await readOnly.page.goto(`${web}/dashboard/badge-rules`)
    await readOnly.page.locator("tbody tr").first().waitFor()
    assert.equal(
      await readOnly.page.getByRole("button", { name: "Add Rule" }).count(),
      0
    )
    assert.equal(
      await readOnly.page.getByRole("switch").first().isDisabled(),
      true
    )
    assert.equal(
      await readOnly.page.getByRole("button", { name: /Actions for/ }).count(),
      0
    )
    await readOnly.page.goto(`${web}/dashboard/badge-rules/new`)
    await readOnly.page
      .getByRole("heading", { name: "You don't have access to this page" })
      .waitFor()
    checks++
    await readOnly.context.close()
    assert.deepEqual(errors, [], "Unexpected browser/hydration errors")
    console.log(
      `Badge browser checks: ${checks} passed. Screenshots: ${output}`
    )
  } finally {
    await browser.close()
  }
}
main().catch((error) => {
  console.error(error)
  process.exitCode = 1
})
