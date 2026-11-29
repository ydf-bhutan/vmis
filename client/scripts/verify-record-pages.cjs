// Controlled browser fixtures: no real API mutations or database changes.
const assert = require("node:assert/strict")
const path = require("node:path")
const fs = require("node:fs")
const { chromium } = require("@playwright/test")
const uid = (n) => `00000000-0000-4000-8000-${String(n).padStart(12, "0")}`
const timestamp = "2026-10-08T06:00:00Z"
const country = {
  id: uid(1),
  name: "Bhutan",
  official_name: null,
  is_bhutan: true,
  structured_locations_enabled: true,
  is_active: true,
  created_at: timestamp,
  updated_at: timestamp,
}
const unstructuredCountry = {
  ...country,
  id: uid(10),
  name: "India",
  is_bhutan: false,
  structured_locations_enabled: false,
}
const types = [
  {
    id: uid(2),
    country_id: country.id,
    code: "DZONGKHAG",
    name: "Dzongkhag",
    category: "ADMINISTRATIVE",
    level_order: 0,
    sort_order: 0,
    is_active: true,
    is_required: true,
    created_at: timestamp,
    updated_at: timestamp,
  },
  {
    id: uid(3),
    country_id: country.id,
    code: "GEWOG",
    name: "Gewog",
    category: "ADMINISTRATIVE",
    level_order: 1,
    sort_order: 1,
    is_active: true,
    is_required: true,
    created_at: timestamp,
    updated_at: timestamp,
  },
  {
    id: uid(11),
    country_id: country.id,
    code: "CHIWOG",
    name: "Chiwog",
    category: "ADMINISTRATIVE",
    level_order: 2,
    sort_order: 2,
    is_active: true,
    is_required: false,
    created_at: timestamp,
    updated_at: timestamp,
  },
]
const rules = [
  { parent_type_id: uid(2), child_type_id: uid(3), created_at: timestamp },
]
const area = {
  id: uid(4),
  name: "Thimphu",
  code: "THI",
  country_id: country.id,
  location_type_id: types[0].id,
  parent_id: null,
  is_active: true,
  local_name: null,
  latitude: null,
  longitude: null,
  sort_order: 0,
  created_at: timestamp,
  updated_at: timestamp,
}
const qualification = {
  id: uid(5),
  name: "Undergraduate",
  description: null,
  is_active: true,
  created_at: timestamp,
  updated_at: timestamp,
}
const permissions = [
  "locations.read",
  "locations.read_inactive",
  "qualifications.read",
  "qualifications.create",
  "qualifications.update",
  "users.read",
  ...["countries", "types", "areas"].flatMap((kind) =>
    ["create", "update", "activate", "deactivate"].map(
      (action) => `locations.${kind}.${action}`
    )
  ),
  "locations.parent_rules.manage",
  "locations.areas.move",
]

async function main() {
  const browser = await chromium.launch({
    executablePath: "C:/Program Files/Google/Chrome/Application/chrome.exe",
    headless: true,
  })
  const errors = [],
    results = []
  const output = path.resolve(
    __dirname,
    "../../server/tmp/record-pages-browser"
  )
  fs.mkdirSync(output, { recursive: true })
  try {
    for (const width of [320, 360, 768, 1440]) {
      const context = await browser.newContext({
        viewport: { width, height: 1000 },
      })
      context.setDefaultTimeout(30000)
      const page = await context.newPage()
      page.on("pageerror", (error) => errors.push(error.message))
      const calls = []
      await context.route("**/api/v1/**", async (route) => {
        const request = route.request(),
          url = new URL(request.url()),
          p = url.pathname
        calls.push({
          p,
          method: request.method(),
          search: url.searchParams.get("search"),
        })
        const respond = (data, paginated = false) =>
          route.fulfill({
            contentType: "application/json",
            body: JSON.stringify({
              success: true,
              message: null,
              data,
              ...(paginated
                ? {
                    meta: {
                      page: 1,
                      page_size: 20,
                      total_items: data.length,
                      total_pages: 1,
                    },
                  }
                : {}),
            }),
          })
        if (p.endsWith("/auth/refresh"))
          return respond({
            access_token: "fixture-token",
            token_type: "bearer",
          })
        if (p.endsWith("/auth/me"))
          return respond({
            id: uid(9),
            username: "reviewer",
            full_name: "Test Reviewer",
            email: "reviewer@example.test",
            status: "ACTIVE",
            permissions,
          })
        if (p.endsWith("/roles")) return respond([], true)
        if (p.endsWith("/onboarding/options"))
          return respond({ membership_requires_verification: false })
        if (
          p.endsWith("/organization-types") ||
          p.endsWith("/public/qualifications")
        )
          return respond([])
        if (p.endsWith("/countries"))
          return respond([country, unstructuredCountry], true)
        if (p.endsWith("/types/options"))
          return respond(
            url.searchParams.get("country_id") === unstructuredCountry.id
              ? []
              : types
          )
        if (p.endsWith("/types")) return respond(types, p.includes("/admin/"))
        if (p.endsWith("/parent-rules"))
          return respond(
            url.searchParams.get("country_id") === unstructuredCountry.id
              ? []
              : rules
          )
        if (p.endsWith("/hierarchy"))
          return respond({ country, types, parent_rules: rules })
        if (p.endsWith("/path")) return respond({ country, locations: [area] })
        if (p.endsWith("/search")) return respond([area])
        if (p === "/api/v1/admin/locations") return respond([area], true)
        if (p.endsWith(area.id)) return respond(area)
        if (p.endsWith("/children")) return respond([], true)
        if (p.endsWith("/admin/qualifications"))
          return respond([qualification], true)
        if (p.endsWith("/users")) return respond([], true)
        errors.push(`Unexpected fixture request: ${p}`)
        return route.fulfill({
          status: 500,
          body: "Unexpected fixture request",
        })
      })
      async function go(tab) {
        await page.goto(
          `http://localhost:3000/dashboard/locations?country=${country.id}&tab=${tab}`,
          { waitUntil: "domcontentloaded", timeout: 60000 }
        )
        await page
          .getByRole("heading", { name: "Location Management", exact: true })
          .waitFor()
      }
      async function checkListing(tab, title) {
        await go(tab)
        await page.getByRole("heading", { name: title, exact: true }).waitFor()
        const tabList = page.getByRole("tablist", {
          name: "Location management sections",
        })
        assert(
          await tabList.evaluate(
            (el) =>
              el.scrollHeight <= el.clientHeight + 1 &&
              el.scrollWidth <= el.clientWidth + 1
          ),
          `Tabs overflow at ${width}`
        )
        assert(
          await page.evaluate(
            () => document.documentElement.scrollWidth <= innerWidth
          ),
          `${tab} listing overflows at ${width}`
        )
        await page.getByRole("button", { name: "Refresh records" }).waitFor()
        await page.screenshot({
          path: path.join(output, `${tab}-${width}.png`),
          fullPage: true,
        })
        if (tab !== "rules") {
          const filters = page.getByRole("button", { name: /^Filters/ })
          if (await filters.count()) await filters.click()
          assert(
            await page.evaluate(
              () => document.documentElement.scrollWidth <= innerWidth
            ),
            `${tab} filters overflow at ${width}`
          )
          await page.screenshot({
            path: path.join(output, `${tab}-filters-${width}.png`),
            fullPage: true,
          })
          if (tab === "locations") {
            await page
              .getByRole("button", { name: /^Location Type(:|$)/ })
              .click()
            await page
              .getByRole("menuitemradio", { name: "Dzongkhag", exact: true })
              .click()
            await page
              .getByRole("button", { name: "Clear filters", exact: true })
              .click()
            await page
              .getByRole("button", { name: /^Location Type(:|$)/ })
              .waitFor()
            await page.getByRole("button", { name: /^View:/ }).click()
            await page
              .getByRole("menuitemradio", { name: "Table", exact: true })
              .click()
            await page
              .getByRole("combobox", { name: "Scope", exact: true })
              .waitFor()
            await page.getByRole("button", { name: /^View:/ }).click()
            await page
              .getByRole("menuitemradio", { name: "Tree", exact: true })
              .click()
            await page
              .getByRole("list", { name: "Location hierarchy", exact: true })
              .waitFor()
          }
          const search = page.getByRole("textbox", {
            name: /^Search (countries|location types|locations)$/,
          })
          await search.fill("Thim")
          await page.waitForResponse(
            (response) =>
              new URL(response.url()).searchParams.get("search") === "Thim"
          )
          await page
            .getByRole("button", { name: "Clear filters", exact: true })
            .click()
          assert.equal(await search.inputValue(), "")
          // Clearing uses cached query data; allow the documented 350 ms search
          // debounce to finish before explicitly refreshing the unfiltered list.
          await page.waitForTimeout(400)
          if (tab === "locations") {
            await page
              .getByRole("combobox", { name: "Country", exact: true })
              .click()
            await page
              .getByRole("option", { name: "India", exact: true })
              .click()
            await page
              .getByRole("heading", { name: "Locations in India", exact: true })
              .waitFor()
            assert.equal(
              new URL(page.url()).searchParams.get("country"),
              unstructuredCountry.id
            )
            await page
              .getByText(
                "Structured location data has not been configured for this country.",
                { exact: true }
              )
              .waitFor()
            await page
              .getByRole("combobox", { name: "Country", exact: true })
              .click()
            await page
              .getByRole("option", { name: "Bhutan", exact: true })
              .click()
            await page
              .getByRole("heading", {
                name: "Locations in Bhutan",
                exact: true,
              })
              .waitFor()
            await page
              .getByRole("list", { name: "Location hierarchy", exact: true })
              .waitFor()
            assert.equal(
              await page
                .getByRole("textbox", { name: "Search locations", exact: true })
                .inputValue(),
              ""
            )
          }
        }
        await Promise.all([
          page.waitForResponse((response) =>
            response.url().includes("/admin/")
          ),
          page.getByRole("button", { name: "Refresh records" }).click(),
        ])
        if (tab === "locations") {
          await page
            .getByRole("tab", { name: "Countries", exact: true })
            .click()
          await page
            .getByRole("heading", { name: "Countries", exact: true })
            .waitFor()
          assert.equal(new URL(page.url()).searchParams.get("tab"), "countries")
          assert.equal(
            new URL(page.url()).searchParams.get("country"),
            country.id
          )
          await page
            .getByRole("tab", { name: "Locations", exact: true })
            .click()
          await page
            .getByRole("heading", { name: "Locations in Bhutan", exact: true })
            .waitFor()
        }
        results.push(
          `${tab}: responsive listing, tabs, filters and refresh at ${width}px`
        )
      }
      async function checkEditor(title, inputLabel) {
        const editor = page.getByRole("region", { name: title, exact: true })
        await editor
          .getByRole("heading", { name: title, exact: true })
          .waitFor()
        if (inputLabel)
          await editor
            .getByRole("textbox", { name: inputLabel, exact: true })
            .waitFor()
        assert.equal(
          await page.locator('[data-slot="sheet-content"]').count(),
          0
        )
        assert(
          await page.evaluate(
            () => document.documentElement.scrollWidth <= innerWidth
          ),
          `${title} overflows at ${width}`
        )
        await editor.getByRole("button", { name: "Back", exact: true }).click()
        await editor.waitFor({ state: "hidden" })
        results.push(
          `${title}: full-page content, Back and no overflow at ${width}px`
        )
      }
      await checkListing("countries", "Countries")
      await page
        .getByRole("button", { name: "Add Country", exact: true })
        .click()
      await checkEditor("Add Country", "Name *")
      await page
        .getByRole("button", { name: "Actions for Bhutan", exact: true })
        .click()
      await page.getByRole("menuitem", { name: "Edit", exact: true }).click()
      await checkEditor("Edit Country", "Name *")
      await checkListing("types", "Location types in Bhutan")
      await page
        .getByRole("button", { name: "Add Location Type", exact: true })
        .click()
      await checkEditor("Add Location Type", "Name *")
      await checkListing("rules", "Parent rules in Bhutan")
      await page
        .getByRole("button", { name: "Add Parent Rule", exact: true })
        .click()
      await page.getByRole("combobox", { name: "Parent Type" }).click()
      assert.equal(await page.getByRole("option", { name: "Gewog" }).count(), 1)
      assert.equal(
        await page.getByRole("option", { name: "Dzongkhag" }).count(),
        0
      )
      await page.getByRole("option", { name: "Gewog" }).click()
      await page.getByRole("combobox", { name: "Child Type" }).click()
      await page.getByRole("option", { name: "Chiwog" }).click()
      await checkEditor("Add Parent Rule")
      await page.getByRole("combobox", { name: "Country", exact: true }).click()
      await page.getByRole("option", { name: "India", exact: true }).click()
      await page.getByRole("heading", { name: "Parent rules in India" }).waitFor()
      await page
        .getByText(/add or activate at least two compatible location types/i)
        .waitFor()
      assert.equal(
        await page.getByRole("button", { name: "Add Parent Rule" }).count(),
        0
      )
      await page.getByRole("button", { name: "View Location Types" }).click()
      await page.getByText("Location types in India", { exact: true }).waitFor()
      await checkListing("locations", "Locations in Bhutan")
      await page
        .getByRole("button", { name: "Add Location", exact: true })
        .click()
      await checkEditor("Add Location", "Name *")
      for (const [action, title, input] of [
        ["Edit", "Edit Location", "Name *"],
        ["Move", "Move Thimphu"],
        ["View path", "Path for Thimphu"],
      ]) {
        await page
          .getByRole("button", { name: "Actions for Thimphu", exact: true })
          .click()
        await page.getByRole("menuitem", { name: action, exact: true }).click()
        await checkEditor(title, input)
      }
      await page.goto("http://localhost:3000/dashboard/qualifications", {
        waitUntil: "domcontentloaded",
        timeout: 60000,
      })
      await page
        .getByRole("button", { name: "Add Qualification", exact: true })
        .click()
      await checkEditor("Add Qualification", "Name *")
      assert.equal(
        calls.filter(
          (call) => call.method !== "GET" && !call.p.endsWith("/auth/refresh")
        ).length,
        0
      )
      await context.close()
    }
    assert.deepEqual(errors, [])
    fs.writeFileSync(
      path.join(output, "results.json"),
      JSON.stringify(
        { results, errors, api: "Controlled fixtures; no real data changes" },
        null,
        2
      )
    )
    console.log(
      `Record pages: ${results.length} browser scenarios passed; no page errors.`
    )
  } finally {
    await browser.close()
  }
}
main().catch((error) => {
  console.error(error)
  process.exitCode = 1
})
