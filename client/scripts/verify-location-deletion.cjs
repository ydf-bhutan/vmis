// Browser fixtures intercept every API request; no real data is changed.
const assert = require("node:assert/strict")
const path = require("node:path")
const { chromium } = require(
  path.resolve(
    __dirname,
    "../../server/tmp/registration-browser/node_modules/playwright"
  )
)
const uid = (n) => `00000000-0000-4000-8000-${String(n).padStart(12, "0")}`
const stamp = {
  created_at: "2026-10-08T06:00:00Z",
  updated_at: "2026-10-08T06:00:00Z",
  is_active: true,
}
const bt = {
  ...stamp,
  id: uid(1),
  name: "Bhutan",
  iso2: "BT",
  iso3: "BTN",
  numeric_code: "064",
  official_name: null,
  structured_locations_enabled: true,
}
const india = {
  ...bt,
  id: uid(2),
  name: "India",
  iso2: "IN",
  iso3: "IND",
  structured_locations_enabled: false,
}
const types = ["DZONGKHAG", "GEWOG", "CHIWOG"].map((code, i) => ({
  ...stamp,
  id: uid(10 + i),
  country_id: bt.id,
  name: ["Dzongkhag", "Gewog", "Chiwog"][i],
  code,
  category: "ADMINISTRATIVE",
  level_order: (i + 1) * 10,
  sort_order: i,
  is_required: i === 0,
}))
const nodes = types.map((t, i) => ({
  ...stamp,
  id: uid(20 + i),
  country_id: bt.id,
  location_type_id: t.id,
  parent_id: i ? uid(19 + i) : null,
  name: ["Tsirang", "Patshaling", "Test Chiwog"][i],
  code: null,
  local_name: null,
  latitude: null,
  longitude: null,
  sort_order: 0,
}))
const rules = types.slice(1).map((t, i) => ({
  parent_type_id: types[i].id,
  child_type_id: t.id,
  created_at: stamp.created_at,
}))
async function main() {
  const browser = await chromium.launch({
    executablePath: "C:/Program Files/Google/Chrome/Application/chrome.exe",
    headless: true,
  })
  const errors = [],
    results = []
  try {
    async function setup(width, allowed = true, guest = false) {
      const context = await browser.newContext({
        viewport: { width, height: 1000 },
      })
      context.setDefaultTimeout(30000)
      const page = await context.newPage(),
        removed = new Set(),
        attempts = new Map(),
        childRequests = []
      page.on("pageerror", (e) => errors.push(e.message))
      await context.route("**/api/v1/**", async (route) => {
        const req = route.request(),
          url = new URL(req.url()),
          p = url.pathname
        const send = (data, paged = false, status = 200) =>
          route.fulfill({
            status,
            contentType: "application/json",
            body: JSON.stringify(
              status >= 400
                ? { detail: data }
                : {
                    success: true,
                    message: null,
                    data,
                    ...(paged
                      ? {
                          meta: {
                            page: 1,
                            page_size: 100,
                            total_items: data.length,
                            total_pages: 1,
                            has_next: false,
                            has_previous: false,
                          },
                        }
                      : {}),
                  }
            ),
          })
        if (p.endsWith("/auth/refresh"))
          return guest
            ? send("Unauthenticated", false, 401)
            : send({ access_token: "fixture-token", token_type: "bearer" })
        if (p.endsWith("/auth/me"))
          return guest
            ? send("Unauthenticated", false, 401)
            : send({
                id: uid(99),
                username: "reviewer",
                full_name: "Test Reviewer",
                email: "reviewer@example.test",
                status: "ACTIVE",
                permissions: [
                  "locations.read",
                  "locations.read_inactive",
                  ...["countries", "types", "areas"].flatMap((r) =>
                    ["update", ...(allowed ? ["delete"] : [])].map(
                      (a) => `locations.${r}.${a}`
                    )
                  ),
                ],
              })
        if (req.method() === "DELETE") {
          const id = p.split("/").at(-1),
            count = (attempts.get(p) ?? 0) + 1
          attempts.set(p, count)
          await new Promise((resolve) => setTimeout(resolve, 700))
          if (count === 1)
            return send(
              "Cannot delete: referenced by historical records. Use deactivation.",
              false,
              409
            )
          removed.add(id)
          return send(null)
        }
        if (req.method() !== "GET") {
          errors.push(`Unexpected mutation ${req.method()} ${p}`)
          return send("Unexpected mutation", false, 500)
        }
        if (p.endsWith("/countries"))
          return send(
            [bt, india].filter((r) => !removed.has(r.id)),
            true
          )
        if (p.endsWith("/types/options"))
          return send(types.filter((r) => !removed.has(r.id)))
        if (p.endsWith("/types"))
          return send(
            types.filter((r) => !removed.has(r.id)),
            p.includes("/admin/")
          )
        if (p.endsWith("/parent-rules")) return send(rules)
        if (p.endsWith("/hierarchy"))
          return send({ country: bt, types, parent_rules: rules })
        if (p.endsWith("/areas")) return send([nodes[0]], true)
        if (p === "/api/v1/admin/locations")
          return send(
            nodes.slice(0, 1).filter((r) => !removed.has(r.id)),
            true
          )
        if (p.endsWith("/children")) {
          const parent = p.split("/").at(-2)
          childRequests.push(parent)
          return send(
            nodes.filter((n) => n.parent_id === parent),
            true
          )
        }
        if (p.endsWith("/onboarding/options"))
          return send({
            membership_requires_verification: false,
            allow_independent_volunteers: true,
            consent_policy: "NONE",
            consent_age_threshold: 18,
          })
        if (p.endsWith("/organizations")) return send([], true)
        if (p.endsWith("/organization-types")) return send([])
        if (
          p.endsWith("/public/qualifications") ||
          p.endsWith("/public/volunteer-terms")
        )
          return send([], true)
        if (p.endsWith("/roles")) return send([], true)
        errors.push(`Unexpected fixture ${p}`)
        return send("Unexpected fixture", false, 500)
      })
      return { page, context, attempts, childRequests }
    }
    async function menu(page, name) {
      await page
        .getByRole("button", { name: `Actions for ${name}`, exact: true })
        .click()
    }
    for (const width of [360, 1440]) {
      const tree = await setup(width)
      await tree.page.goto(
        `http://localhost:3000/dashboard/locations?country=${bt.id}&tab=locations`,
        { waitUntil: "domcontentloaded" }
      )
      await tree.page
        .getByRole("button", { name: "Expand Tsirang", exact: true })
        .click()
      await tree.page
        .getByRole("button", { name: "Expand Patshaling", exact: true })
        .click()
      await tree.page.getByText("Test Chiwog", { exact: true }).waitFor()
      assert.equal(
        await tree.page
          .getByRole("button", { name: /(?:Expand|Collapse) Test Chiwog/ })
          .count(),
        0
      )
      assert(!tree.childRequests.includes(nodes[2].id))
      assert.equal(
        await tree.page
          .getByText("No locations added yet.", { exact: true })
          .count(),
        0
      )
      assert(
        await tree.page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth + 1
        )
      )
      await tree.page.screenshot({
        path: path.resolve(
          __dirname,
          `../../server/tmp/location-tree-spacing-${width}.png`
        ),
        fullPage: true,
      })
      await tree.context.close()

      const empty = await setup(width)
      await empty.context.route(
        `**/api/v1/admin/locations/${nodes[0].id}/children*`,
        (route) =>
          route.fulfill({
            contentType: "application/json",
            body: JSON.stringify({
              success: true,
              message: null,
              data: [],
              meta: {
                page: 1,
                page_size: 20,
                total_items: 0,
                total_pages: 0,
                has_next: false,
              },
            }),
          })
      )
      await empty.page.goto(
        `http://localhost:3000/dashboard/locations?country=${bt.id}&tab=locations`,
        { waitUntil: "domcontentloaded" }
      )
      await empty.page
        .getByRole("button", { name: "Expand Tsirang", exact: true })
        .click()
      const hint = empty.page.getByText("No locations added yet.", {
        exact: true,
      })
      await hint.waitFor()
      assert(
        await hint.evaluate((el) => {
          const padding = getComputedStyle(el.parentElement)
          return (
            parseFloat(padding.paddingTop) >= 8 &&
            parseFloat(padding.paddingBottom) >= 8
          )
        })
      )
      await empty.page
        .getByRole("button", { name: "Collapse Tsirang", exact: true })
        .click()
      await hint.waitFor({ state: "hidden" })
      await empty.context.close()
      results.push(
        `${width}px tree: terminal Chiwog, padded empty branch, collapse, no overflow`
      )
      for (const [tab, name, suffix] of [
        ["countries", "India", `countries/${india.id}`],
        ["types", "Chiwog", `types/${types[2].id}`],
        ["locations", "Tsirang", nodes[0].id],
      ]) {
        const { context, page, attempts } = await setup(width)
        await page.goto(
          `http://localhost:3000/dashboard/locations?country=${bt.id}&tab=${tab}`,
          { waitUntil: "domcontentloaded" }
        )
        await menu(page, name)
        await page
          .getByRole("menuitem", { name: "Delete", exact: true })
          .click()
        let dialog = page.getByRole("alertdialog")
        await dialog
          .getByRole("button", { name: "Cancel", exact: true })
          .click()
        assert.equal(attempts.size, 0)
        if (tab === "locations") {
          // Cover table actions as well as the tree action above.
          await page.getByRole("button", { name: /^View:/ }).click()
          await page
            .getByRole("menuitemradio", { name: "Table", exact: true })
            .click()
        }
        await menu(page, name)
        await page
          .getByRole("menuitem", { name: "Delete", exact: true })
          .click()
        dialog = page.getByRole("alertdialog")
        await dialog
          .getByRole("button", { name: "Delete permanently", exact: true })
          .click()
        await dialog
          .getByRole("button", { name: "Deleting…", exact: true })
          .waitFor()
        assert(
          await dialog
            .getByRole("button", { name: "Cancel", exact: true })
            .isDisabled()
        )
        await page.keyboard.press("Escape")
        assert(await dialog.isVisible())
        await dialog
          .getByRole("alert")
          .filter({ hasText: "historical records" })
          .waitFor()
        assert(
          await page
            .getByRole("button", {
              name: `Actions for ${name}`,
              exact: true,
              includeHidden: true,
            })
            .count()
        )
        await dialog
          .getByRole("button", { name: "Delete permanently", exact: true })
          .click()
        await dialog.waitFor({ state: "hidden" })
        await page
          .getByRole("button", { name: `Actions for ${name}`, exact: true })
          .waitFor({ state: "hidden" })
        assert.equal(attempts.get(`/api/v1/admin/locations/${suffix}`), 2)
        assert(
          await page.evaluate(
            () => document.documentElement.scrollWidth <= innerWidth + 1
          )
        )
        results.push(
          `${width}px ${tab}: cancel, pending, conflict, retry, refresh`
        )
        await context.close()
      }
    }
    const readonly = await setup(1440, false)
    await readonly.page.goto(
      `http://localhost:3000/dashboard/locations?country=${bt.id}&tab=countries`,
      { waitUntil: "domcontentloaded" }
    )
    await menu(readonly.page, "India")
    assert.equal(
      await readonly.page
        .getByRole("menuitem", { name: "Delete", exact: true })
        .count(),
      0
    )
    await readonly.context.close()
    const { page, context } = await setup(360, false, true)
    await page.goto("http://localhost:3000/register", {
      waitUntil: "domcontentloaded",
    })
    const choose = async (id, name) => {
      await page.locator(`#${id}`).click()
      await page.getByRole("option", { name, exact: true }).click()
    }
    await page.locator("#firstName").fill("Test")
    await choose("gender", "Other")
    await page.locator("#dateOfBirth").fill("2004-01-01")
    await page.locator("#phone").fill("17234567")
    await page
      .getByRole("button", { name: "Continue", exact: true })
      .last()
      .click()
    await page
      .getByRole("button", {
        name: "Register without an organization",
        exact: true,
      })
      .click()
    await choose("country", "Bhutan")
    await choose("dzongkhag", "Tsirang")
    await choose("gewog", "Patshaling")
    await choose("chiwog", "Test Chiwog")
    assert.equal(await page.locator("#village").count(), 0)
    await choose("country", "India")
    assert.equal(await page.locator("#chiwog").count(), 0)
    await choose("country", "Bhutan")
    assert(await page.locator("#chiwog").isDisabled())
    assert(!(await page.locator("#chiwog").innerText()).includes("Test Chiwog"))
    assert(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth + 1
      )
    )
    await context.close()
    assert.deepEqual(errors, [])
    console.log(
      JSON.stringify(
        {
          passed: results,
          permissions: "Delete hidden without permission",
          registration: "Chiwog cascade and country reset passed",
          pageErrors: errors,
        },
        null,
        2
      )
    )
  } finally {
    await browser.close()
  }
}
main().catch((e) => {
  console.error(e)
  process.exitCode = 1
})
