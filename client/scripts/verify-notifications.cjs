// Controlled UI fixtures; Redis/Celery/SSE integration is verified by the backend live harness.
const assert = require("node:assert/strict")
const fs = require("node:fs")
const path = require("node:path")
const { chromium } = require(
  path.resolve(
    __dirname,
    "../../server/tmp/registration-browser/node_modules/playwright"
  )
)
const output = path.resolve(__dirname, "../../server/tmp/notification-browser")
const web = process.env.NOTIFICATION_TEST_WEB || "http://localhost:3000"
const uid = (n) => `00000000-0000-4000-8000-${String(n).padStart(12, "0")}`
const stamp = "2026-10-08T04:00:00Z"
let checks = 0
async function main() {
  fs.mkdirSync(output, { recursive: true })
  const browser = await chromium.launch({
    headless: true,
    executablePath: "C:/Program Files/Google/Chrome/Application/chrome.exe",
  })
  const context = await browser.newContext({
    viewport: { width: 1440, height: 1000 },
  })
  const state = {
    fail: false,
    failMutation: false,
    empty: false,
    calls: [],
    preferences: ["WORKFLOW", "EVENT", "RECOGNITION"].map((category) => ({
      category,
      in_app: true,
      email: true,
    })),
    items: Array.from({ length: 25 }, (_, i) => ({
      id: uid(i + 10),
      message_id: uid(i + 100),
      type: "workflow.updated",
      category: "WORKFLOW",
      title:
        i === 0
          ? "Coordinator application approved"
          : i === 1
            ? "Consent review required"
            : `VMIS update ${i + 1}`,
      body:
        i === 0
          ? "A new update is available. <script>window.notificationInjected=true</script>"
          : "Sign in to review this update within your assigned scope.",
      action_path: "/dashboard",
      read_at: i < 2 ? null : stamp,
      created_at: stamp,
    })),
  }
  await context.route("**/api/v1/**", async (route) => {
    const request = route.request(),
      url = new URL(request.url()),
      p = url.pathname,
      method = request.method(),
      body = request.postDataJSON()
    state.calls.push({ p, method, body })
    const respond = (data, status = 200, meta) =>
      route.fulfill({
        status,
        contentType: "application/json",
        body: JSON.stringify(
          status >= 400
            ? { detail: data }
            : { success: true, message: "OK", data, ...(meta ? { meta } : {}) }
        ),
      })
    const list = () =>
      respond([], 200, {
        page: 1,
        page_size: 20,
        total_items: 0,
        total_pages: 0,
        has_next: false,
        has_previous: false,
      })
    if (p.endsWith("/auth/refresh"))
      return respond({
        access_token: "notification-fixture-token",
        token_type: "bearer",
      })
    if (p.endsWith("/auth/me"))
      return respond({
        id: uid(1),
        username: "notification-tester",
        email: "notification-tester@example.com",
        status: "ACTIVE",
        permissions: [],
      })
    if (
      p.endsWith("/roles") ||
      p.endsWith("/locations/countries") ||
      p.includes("/public/")
    )
      return list()
    if (p.endsWith("/organization-types")) return respond([])
    if (p.endsWith("/onboarding/options"))
      return respond({ membership_requires_verification: false })
    if (p.endsWith("/notifications/stream"))
      return respond("Stream fixtures disabled", 404)
    if (p.endsWith("/notifications/unread-count"))
      return respond({
        count: state.empty ? 0 : state.items.filter((i) => !i.read_at).length,
      })
    if (p.endsWith("/notification-preferences"))
      return respond(state.preferences)
    if (p.includes("/notification-preferences/")) {
      if (state.failMutation)
        return respond("Preferences could not be saved", 503)
      Object.assign(
        state.preferences.find((i) => i.category === p.split("/").at(-1)),
        body
      )
      return respond(body)
    }
    if (p.endsWith("/notifications/read-all")) {
      state.items.forEach((i) => (i.read_at = stamp))
      return respond({ updated: state.items.length })
    }
    if (p.endsWith("/notifications")) {
      if (state.fail) return respond("Inbox temporarily unavailable", 503)
      const rows = state.empty
          ? []
          : state.items.filter(
              (i) =>
                url.searchParams.get("unread_only") !== "true" || !i.read_at
            ),
        limit = Number(url.searchParams.get("limit") || 20),
        start = url.searchParams.get("cursor") ? 20 : 0
      return respond(rows.slice(start, start + limit), 200, {
        next_cursor: rows.length > start + limit ? "next" : null,
        has_more: rows.length > start + limit,
        limit,
      })
    }
    if (p.includes("/notifications/")) {
      if (state.failMutation) return respond("Notification update denied", 403)
      const id = p.split("/").find((s) => s.startsWith("00000000")),
        item = state.items.find((i) => i.id === id)
      if (method === "DELETE")
        state.items = state.items.filter((i) => i.id !== id)
      else item.read_at = body.is_read ? stamp : null
      return respond(item || null)
    }
    return respond("Unknown fixture", 404)
  })
  async function openOptions(name) {
    await page.getByRole("button", { name: "Options", exact: true }).click()
    await page.getByRole("menuitem", { name, exact: true }).click()
  }
  async function rowAction(title, name) {
    await page
      .getByRole("button", { name: `Actions for ${title}`, exact: true })
      .click()
    await page.getByRole("menuitem", { name, exact: true }).click()
  }
  const page = await context.newPage(),
    errors = []
  page.on("pageerror", (e) => errors.push(e.message))
  try {
    for (const width of [320, 768, 1440]) {
      await page.setViewportSize({ width, height: 1000 })
      await page.goto(web + "/dashboard/notifications", {
        waitUntil: "domcontentloaded",
        timeout: 90000,
      })
      await page
        .getByRole("heading", { name: "Notifications", level: 1, exact: true })
        .waitFor()
      await page
        .getByRole("heading", {
          name: "Coordinator application approved",
          exact: true,
        })
        .waitFor()
      assert.equal(
        await page.evaluate(
          () => document.documentElement.scrollWidth > innerWidth
        ),
        false
      )
      assert.equal(
        await page.evaluate(() => Boolean(window.notificationInjected)),
        false
      )
      await page.screenshot({
        path: path.join(output, `inbox-${width}.png`),
        fullPage: true,
      })
      checks++
      await openOptions("Preferences")
      await page
        .getByRole("heading", { name: "Notification preferences", exact: true })
        .waitFor()
      await page.getByRole("switch").first().waitFor()
      assert.equal(
        await page.evaluate(
          () => document.documentElement.scrollWidth > innerWidth
        ),
        false
      )
      await page.screenshot({
        path: path.join(output, `preferences-${width}.png`),
        fullPage: true,
      })
      checks++
      await page.getByRole("button", { name: /^Notifications,/ }).click()
      await page
        .getByRole("button", {
          name: "Mark all notifications read",
          exact: true,
        })
        .waitFor()
      const popup = page.locator('[data-slot="popover-content"]')
      const details = popup.getByRole("link", {
        name: /Coordinator application approved/,
      })
      await details.hover()
      assert.equal(
        await details.evaluate(
          (node) => getComputedStyle(node).textDecorationLine
        ),
        "none"
      )
      const viewAll = popup.getByText("View all notifications", { exact: true })
      await viewAll.hover()
      assert.equal(
        await viewAll.evaluate(
          (node) => getComputedStyle(node).textDecorationLine
        ),
        "none"
      )
      checks += 2
      assert.equal(
        await page.evaluate(
          () => document.documentElement.scrollWidth > innerWidth
        ),
        false
      )
      await page.screenshot({
        path: path.join(output, `bell-${width}.png`),
        fullPage: true,
      })
      checks++
      await page.keyboard.press("Escape")
    }
    await page.getByRole("button", { name: "Load more", exact: true }).click()
    await page
      .getByRole("heading", { name: "VMIS update 25", exact: true })
      .waitFor()
    checks++
    await page.getByRole("tab", { name: "Unread", exact: true }).click()
    await page
      .getByRole("heading", { name: "Consent review required", exact: true })
      .waitFor()
    assert.equal(
      await page.getByRole("button", { name: /^Actions for / }).count(),
      2
    )
    checks++
    state.failMutation = true
    await rowAction("Coordinator application approved", "Mark as read")
    await page
      .getByText("Notification update denied", { exact: true })
      .waitFor()
    assert.equal(state.items[0].read_at, null)
    state.failMutation = false
    await rowAction("Coordinator application approved", "Mark as read")
    await page
      .getByRole("heading", {
        name: "Coordinator application approved",
        exact: true,
      })
      .waitFor({ state: "hidden" })
    checks++
    await page.getByRole("tab", { name: "All", exact: true }).click()
    await rowAction("Consent review required", "Dismiss")
    await page
      .getByRole("heading", { name: "Consent review required", exact: true })
      .waitFor({ state: "hidden" })
    checks++
    if (!(await page.getByRole("switch").first().isVisible()))
      await openOptions("Preferences")
    await page
      .getByRole("switch", {
        name: "Email notifications for Events",
        exact: true,
      })
      .click()
    await page
      .getByText("Notification preferences updated.", { exact: true })
      .waitFor()
    assert.equal(
      state.preferences.find((p) => p.category === "EVENT").email,
      false
    )
    checks++
    await page.getByRole("tab", { name: "Unread", exact: true }).click()
    await page
      .getByRole("heading", { name: "You're all caught up", exact: true })
      .waitFor()
    checks++
    assert.deepEqual(errors, [])
    console.log(
      `Notification browser checks: ${checks} passed. Screenshots: ${output}`
    )
  } catch (error) {
    await page.screenshot({
      path: path.join(output, "failure.png"),
      fullPage: true,
    })
    console.error(
      "Rendered switches:",
      await page.getByRole("switch").evaluateAll((nodes) =>
        nodes.map((node) => ({
          label: node.getAttribute("aria-label"),
          html: node.outerHTML,
        }))
      )
    )
    console.error("Page errors:", errors)
    throw error
  } finally {
    await context.close()
    await browser.close()
  }
}
main().catch((e) => {
  console.error(e)
  process.exitCode = 1
})
