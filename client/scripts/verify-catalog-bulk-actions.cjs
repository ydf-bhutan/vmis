// Browser UI checks with controlled API fixtures; backend integration tests use PostgreSQL.
const assert = require("node:assert/strict")
const path = require("node:path")
const fs = require("node:fs")
const { chromium } = require("@playwright/test")
const web = process.env.CATALOG_TEST_WEB || "http://localhost:3000"
const output = path.resolve(__dirname, "../../server/tmp/catalog-bulk-browser")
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
      duration_months: 12,
      duration_years: 1,
      code: `FIXTURE_${n}`,
      recognition_level_id: uid(100 + n),
      measurement_type: "VERIFIED_VOLUNTEER_HOURS",
      threshold_value: "100",
      eligible_user_type: "VOLUNTEER",
      award_method: "AUTOMATIC",
      effective_at: timestamp,
      expires_at: null,

      created_at: timestamp,
      updated_at: timestamp,
    }))
  state.locationRows = {
    countries: [0, 1].map((i) => ({
      id: uid(400 + i),
      name: i ? "Nepal" : "Bhutan",
      iso2: i ? "NP" : "BT",
      iso3: i ? "NPL" : "BTN",
      is_active: true,
      structured_locations_enabled: true,
    })),
    types: [0, 1].map((i) => ({
      id: uid(410 + i),
      country_id: uid(400),
      name: i ? "Gewog" : "Dzongkhag",
      code: i ? "GEWOG" : "DZONGKHAG",
      is_active: true,
      category: "ADMINISTRATIVE",
      level_order: i + 1,
      is_required: true,
      sort_order: i,
    })),
    areas: [0, 1, 2].map((i) => ({
      id: uid(420 + i),
      country_id: uid(400),
      name: `Area ${i + 1}`,
      location_type_id: uid(410),
      is_active: true,
      parent_id: null,
    })),
    rules: [{ parent_type_id: uid(410), child_type_id: uid(411) }],
  }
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
    if (p.startsWith("/api/v1/admin/locations")) {
      const segments = p
        .slice("/api/v1/admin/locations".length)
        .split("/")
        .filter(Boolean)
      const resource = ["countries", "types", "parent-rules"].includes(
        segments[0]
      )
        ? segments.shift()
        : "areas"
      const key = resource === "parent-rules" ? "rules" : resource
      const rows = state.locationRows[key]
      if (key === "rules") {
        if (method === "DELETE")
          state.locationRows.rules = rows.filter(
            (r) =>
              !(
                r.parent_type_id === segments[0] &&
                r.child_type_id === segments[1]
              )
          )
        return respond(method === "GET" ? state.locationRows.rules : null)
      }
      const row = rows.find((r) => r.id === segments[0])
      if (method === "DELETE") {
        state.locationRows[key] = rows.filter((r) => r.id !== segments[0])
        return respond(null)
      }
      if (
        method === "POST" &&
        ["deactivate", "activate"].includes(segments[1])
      ) {
        row.is_active = segments[1] === "activate"
        return respond(row)
      }
      if (segments.includes("children")) return paginate([])
      if (row) return respond(row)
      const filtered = url.searchParams.has("is_active")
        ? rows.filter(
            (r) =>
              r.is_active === (url.searchParams.get("is_active") === "true")
          )
        : rows
      return paginate(filtered, 1, 100)
    }
    if (p.endsWith("/badge-rules/options"))
      return respond({
        eligible_user_types: [],
        measurement_types: [],
        award_methods: [],
        artwork: {
          purpose: "BADGE_ARTWORK",
          max_size_bytes: 1024,
          mime_types: [],
        },
      })
    if (
      p.endsWith("/roles") ||
      p.endsWith("/locations/countries") ||
      p.includes("/public/")
    )
      return paginate([])
    if (p.endsWith("/onboarding/options"))
      return respond({ membership_requires_verification: false })
    const match = p.match(
      /^\/api\/v1\/(?:admin\/)?(event-types|skills|occupations|sdgs|gnh-pillars|focus-areas|resource-categories|volunteer-terms|qualifications|organization-types|badge-rules)(?:\/([^/]+))?(\/status|\/deactivate|\/activate)?$/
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
    if (kind === "organization-types" && method === "POST" && status) {
      row.is_active = status === "/activate"
      return respond(row)
    }
    if (
      method === "POST" ||
      method === "PUT" ||
      (method === "PATCH" && !status)
    ) {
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
      if (state.failDelete && id === uid(11))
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

Object.assign(catalogs, {
  sdgs: { singular: "SDG", plural: "sdgs", permission: "sdgs" },
  "gnh-pillars": {
    singular: "GNH pillar",
    plural: "gnh pillars",
    permission: "gnh_pillars",
  },
  "focus-areas": {
    singular: "Focus area",
    plural: "focus areas",
    permission: "focus_areas",
  },
  "resource-categories": {
    singular: "Resource category",
    plural: "resource categories",
    permission: "resource_categories",
  },
  "volunteer-terms": {
    singular: "Volunteer term",
    plural: "volunteer terms",
    permission: "volunteer_terms",
  },
  qualifications: {
    singular: "Qualification",
    plural: "qualifications",
    permission: "qualifications",
  },
  "organization-types": {
    singular: "Organization type",
    plural: "organization types",
    permission: "organizations.types",
  },
  "badge-rules": {
    singular: "Badge rule",
    plural: "rules",
    permission: "badge_rules",
  },
})
grants.push(
  "organizations.types.manage",
  "locations.read",
  "locations.read_inactive",
  "locations.parent_rules.manage",
  ...["countries", "types", "areas"].flatMap((k) =>
    ["create", "read", "update", "delete", "deactivate", "activate"].map(
      (a) => `locations.${k}.${a}`
    )
  ),
  ...Object.values(catalogs).flatMap((c) =>
    ["create", "read", "update", "delete", "deactivate", "activate"].map(
      (a) => `${c.permission}.${a}`
    )
  )
)

async function chooseBulk(page, action) {
  await page.getByRole("button", { name: /Bulk actions/ }).click()
  await page
    .getByRole("menuitem", { name: `${action} selected`, exact: true })
    .click()
  await page.getByRole("alertdialog").waitFor()
}
async function clearDialog(page) {
  await page
    .getByRole("alertdialog")
    .getByRole("button", { name: "Cancel", exact: true })
    .click()
  await page.getByRole("alertdialog").waitFor({ state: "hidden" })
}
async function main() {
  fs.mkdirSync(output, { recursive: true })
  const browser = await chromium.launch({
    headless: true,
    executablePath:
      process.env.CHROME_PATH ||
      "C:/Program Files/Google/Chrome/Application/chrome.exe",
  })
  try {
    let { context, page, state } = await setup(browser)
    const scenarios = [
      ...Object.keys(catalogs).map((kind) => ({
        kind,
        url: `/dashboard/${kind}`,
        name: `${catalogs[kind].singular} 01`,
        deactivate: true,
        remove: true,
      })),
      ...["countries", "types", "locations", "rules"].map((tab) => ({
        kind: `locations-${tab}`,
        url: `/dashboard/locations?tab=${tab}`,
        name:
          tab === "countries"
            ? "Bhutan"
            : tab === "types"
              ? "Dzongkhag"
              : tab === "locations"
                ? "Area 1"
                : "Dzongkhag to Gewog",
        deactivate: tab !== "rules",
        remove: true,
      })),
    ]
    for (const scenario of scenarios.filter(
      (scenario) =>
        !process.env.CATALOG_TEST_SCENARIOS ||
        scenario.kind.startsWith(process.env.CATALOG_TEST_SCENARIOS)
    )) {
      await context.close()
      ;({ context, page, state } = await setup(browser))
      for (const width of [320, 768, 1440]) {
        await page.setViewportSize({ width, height: 1000 })
        await page.goto(web + scenario.url, { waitUntil: "domcontentloaded" })
        const bulk = page.getByRole("button", { name: /Bulk actions/ })
        await bulk.waitFor({ timeout: 60000 })
        const check = page.getByRole("checkbox", {
          name: `Select ${scenario.name}`,
          exact: true,
        })
        await check.waitFor()
        await check.click()
        await bulk.filter({ hasText: "(1)" }).waitFor()
        assert.equal(
          await page.evaluate(
            () => document.documentElement.scrollWidth > innerWidth
          ),
          false,
          `${scenario.kind} overflow at ${width}`
        )
        const bounds = await bulk.boundingBox()
        assert(bounds.x + bounds.width <= width + 1)
        if (width === 320)
          await page.screenshot({
            path: path.join(output, `${scenario.kind}-${width}.png`),
          })
        if (width === 1440) {
          const before = state.calls.filter((c) => c.method !== "GET").length
          await chooseBulk(page, scenario.deactivate ? "Deactivate" : "Delete")
          assert.equal(
            state.calls.filter((c) => c.method !== "GET").length,
            before,
            "Opening confirmation must not write"
          )
          await clearDialog(page)
          await page.screenshot({
            path: path.join(output, `${scenario.kind}-${width}.png`),
          })
        }
        checks++
      }
      // Exercise the actual configured transport on each page, against synthetic state.
      await chooseBulk(page, scenario.deactivate ? "Deactivate" : "Delete")
      const dialog = page.getByRole("alertdialog")
      const response = page.waitForResponse(
        (r) =>
          r.request().method() ===
            (scenario.deactivate
              ? scenario.kind.startsWith("locations-") ||
                scenario.kind === "organization-types"
                ? "POST"
                : "PATCH"
              : "DELETE") && r.status() === 200
      )
      await dialog
        .getByRole("button", {
          name: scenario.deactivate ? "Deactivate selected" : "Delete selected",
          exact: true,
        })
        .click()
      await response
      await dialog.waitFor({ state: "hidden" })
      checks++
      if (scenario.deactivate) {
        await page.goto(web + scenario.url)
        if (scenario.kind.startsWith("locations-")) {
          await page
            .getByRole("button", { name: "Status: Active", exact: true })
            .click()
          await page
            .getByRole("menuitemradio", { name: "All statuses", exact: true })
            .click()
          await page.keyboard.press("Escape")
        }
        await page
          .getByRole("checkbox", {
            name: `Select ${scenario.name}`,
            exact: true,
          })
          .click()
        await chooseBulk(page, "Reactivate")
        await page
          .getByRole("alertdialog")
          .getByRole("button", { name: "Reactivate selected", exact: true })
          .click()
        await page.getByRole("alertdialog").waitFor({ state: "hidden" })
        if (!scenario.kind.startsWith("locations-"))
          assert.equal(state.records[scenario.kind][0].is_active, true)
        checks++
      }
      if (scenario.remove && scenario.deactivate) {
        await page.goto(web + scenario.url)
        const candidate = page
          .getByRole("checkbox", { name: /^Select (?!all records)/ })
          .first()
        await candidate.click()
        await chooseBulk(page, "Delete")
        const response = page.waitForResponse(
          (r) => r.request().method() === "DELETE" && r.status() === 200
        )
        await page
          .getByRole("alertdialog")
          .getByRole("button", { name: "Delete selected", exact: true })
          .click()
        await response
        await page.getByRole("alertdialog").waitFor({ state: "hidden" })
        checks++
      }
      console.log(
        `${scenario.kind}: selection/confirmation at 320/768/1440 and bulk transport passed`
      )
    }
    await context.close()
    ;({ context, page, state } = await setup(browser))
    for (const kind of Object.keys(catalogs)) {
      for (const width of [320, 1440]) {
        await page.setViewportSize({ width, height: 1000 })
        await page.goto(`${web}/dashboard/${kind}/new`)
        const description = page.locator("textarea")
        await description.waitFor()
        assert.equal(
          await description.getAttribute("maxlength"),
          "10000",
          `${kind} description limit`
        )
        const name = page.locator('input[maxlength="255"]').first()
        await name.waitFor()
        await name.fill("Example name")
        await description.fill("Example description")
        const helpers = page.locator('[data-slot="catalog-character-count"]')
        assert.equal(
          await helpers.count(),
          2,
          `${kind} should have name and description counters`
        )
        assert((await helpers.nth(0).innerText()).includes("12/255 characters"))
        assert(
          (await helpers.nth(1).innerText()).includes("19/10,000 characters")
        )
        assert.equal(
          await helpers.nth(0).evaluate((el) => getComputedStyle(el).textAlign),
          "right"
        )
        assert.equal(
          await helpers.nth(1).evaluate((el) => getComputedStyle(el).textAlign),
          "right"
        )
        const counterBox = await helpers.nth(1).boundingBox(),
          fieldBox = await description.boundingBox()
        assert(
          counterBox.y >= fieldBox.y + fieldBox.height - 1,
          `${kind} description counter should be below its textarea`
        )
        assert.equal(
          await page.evaluate(
            () => document.documentElement.scrollWidth > innerWidth
          ),
          false,
          `${kind} form overflow`
        )
        await page.screenshot({
          path: path.join(output, `${kind}-form-${width}.png`),
        })
        checks++
      }
    }
    await page.setViewportSize({ width: 1440, height: 1000 })
    for (const tab of ["countries", "types", "locations"]) {
      for (const width of [320, 1440]) {
        await page.setViewportSize({ width, height: 1000 })
        await page.goto(`${web}/dashboard/locations?tab=${tab}`)
        const addName =
          tab === "countries"
            ? "Add Country"
            : tab === "types"
              ? "Add Location Type"
              : "Add Location"
        await page.getByRole("button", { name: addName, exact: true }).click()
        const names = page.locator('input[maxlength="255"]')
        await names.first().waitFor()
        const counters = page.locator('[data-slot="catalog-character-count"]')
        assert.equal(
          await counters.count(),
          await names.count(),
          `${tab} name counters`
        )
        for (const counter of await counters.all())
          assert.equal(
            await counter.evaluate((el) => getComputedStyle(el).textAlign),
            "right"
          )
        assert.equal(
          await page.evaluate(
            () => document.documentElement.scrollWidth > innerWidth
          ),
          false,
          `${tab} form overflow`
        )
        checks++
      }
    }
    await page.setViewportSize({ width: 1440, height: 1000 })
    // Partial deletion: successful IDs are removed from selection; only conflicts are retried.
    await page.goto(web + "/dashboard/sdgs")
    for (const name of ["SDG 01", "SDG 02", "SDG 03"])
      await page
        .getByRole("checkbox", { name: `Select ${name}`, exact: true })
        .click()
    await chooseBulk(page, "Delete")
    state.failDelete = true
    await page
      .getByRole("alertdialog")
      .getByRole("button", { name: "Delete selected", exact: true })
      .click()
    await page.getByRole("alertdialog").getByRole("alert").waitFor()
    assert.equal(
      state.records.sdgs.some((r) => r.id === uid(10)),
      false
    )
    assert.equal(
      state.records.sdgs.some((r) => r.id === uid(11)),
      true
    )
    assert.equal(
      state.records.sdgs.some((r) => r.id === uid(12)),
      false
    )
    const writes = state.calls.filter((c) => c.method === "DELETE").length
    state.failDelete = false
    await page
      .getByRole("alertdialog")
      .getByRole("button", { name: "Retry failed records" })
      .click()
    await page.getByRole("alertdialog").waitFor({ state: "hidden" })
    assert.equal(
      state.calls.filter((c) => c.method === "DELETE").length,
      writes + 1
    )
    checks++
    // Changing pages/search clears selection, including the debounce window.
    await page.goto(web + "/dashboard/event-types")
    await page
      .getByRole("checkbox", { name: "Select Event Type 03", exact: true })
      .click()
    await page.getByRole("button", { name: "Go to next page" }).click()
    await page
      .getByRole("checkbox", { name: "Select Event Type 11", exact: true })
      .waitFor()
    assert(
      await page
        .getByRole("button", { name: "Bulk actions", exact: true })
        .isDisabled()
    )
    await page
      .getByRole("checkbox", { name: "Select Event Type 11", exact: true })
      .click()
    await page.getByRole("textbox", { name: "Search event types" }).fill("12")
    await page
      .getByRole("button", { name: "Bulk actions", exact: true })
      .waitFor()
    assert(
      await page
        .getByRole("button", { name: "Bulk actions", exact: true })
        .isDisabled()
    )
    checks++
    await context.close()
    for (const permissions of [["sdgs.read"], ["sdgs.read", "sdgs.delete"]]) {
      const { context, page } = await setup(browser, permissions)
      await page.goto(web + "/dashboard/sdgs")
      await page.getByRole("link", { name: "SDG 01", exact: true }).waitFor()
      if (permissions.length === 1) {
        assert.equal(await page.getByRole("checkbox").count(), 0)
        assert.equal(
          await page.getByRole("button", { name: /Bulk actions/ }).count(),
          0
        )
      } else {
        await page
          .getByRole("checkbox", { name: "Select SDG 01", exact: true })
          .click()
        await page.getByRole("button", { name: /Bulk actions/ }).click()
        await page
          .getByRole("menuitem", { name: "Delete selected", exact: true })
          .waitFor()
        assert.equal(
          await page
            .getByRole("menuitem", { name: "Deactivate selected", exact: true })
            .count(),
          0
        )
      }
      await context.close()
      checks++
    }
    assert.deepEqual(errors, [], "Unexpected browser or hydration errors")
    console.log(
      `Bulk catalog browser checks: ${checks} passed. Screenshots: ${output}`
    )
  } finally {
    await browser.close()
  }
}
main().catch((error) => {
  console.error(error)
  process.exitCode = 1
})
