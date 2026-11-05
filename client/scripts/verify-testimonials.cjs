// Isolated API fixtures verify the dashboard without modifying real accounts.
const assert = require("node:assert/strict")
const fs = require("node:fs")
const path = require("node:path")
const { chromium } = require(
  process.env.PLAYWRIGHT_MODULE ||
    path.resolve(
      __dirname,
      "../../server/tmp/testimonials-browser/node_modules/playwright"
    )
)

const origin = process.env.CLIENT_URL || "http://localhost:3000"
const output = path.resolve(
  __dirname,
  "../../server/tmp/testimonials-browser/screenshots"
)
const uid = (number) =>
  `00000000-0000-4000-8000-${String(number).padStart(12, "0")}`
const timestamp = "2026-10-13T06:00:00Z"
const statuses = ["PENDING", "PUBLISHED", "REJECTED", "UNPUBLISHED"]

async function main() {
  fs.mkdirSync(output, { recursive: true })
  const browser = await chromium.launch({
    executablePath:
      process.env.CHROME_PATH ||
      "C:/Program Files/Google/Chrome/Application/chrome.exe",
    headless: true,
  })
  const errors = []
  async function session(role, width = 1440, permissions) {
    const admin = role === "ADMIN"
    const context = await browser.newContext({
      viewport: { width, height: 1000 },
    })
    const page = await context.newPage()
    page.setDefaultTimeout(20000)
    page.on("pageerror", (error) => errors.push(error.message))
    const user = {
      id: uid(1),
      email: "participant@example.test",
      username: "participant",
      full_name: "Test Participant",
      status: "ACTIVE",
      permissions:
        permissions ||
        (admin
          ? [
              "testimonials.read_all",
              "testimonials.publish",
              "testimonials.reject",
              "testimonials.unpublish",
            ]
          : [
              "testimonials.read_own",
              "testimonials.create_own",
              "testimonials.withdraw_own",
              "testimonials.delete_own",
            ]),
    }
    const records = statuses.map((status, index) => ({
      id: uid(10 + index),
      submitter_user_id: user.id,
      submitter_name: user.full_name,
      submitter_email: user.email,
      user_type: role,
      title: `Experience ${status}`,
      related_activity: "Community clean-up",
      experience_description: "I volunteered with my community.",
      lessons_learned: "I learned to listen and work as a team.",
      status,
      created_at: timestamp,
      updated_at: timestamp,
      published_at: null,
      status_changed_at: null,
      status_changed_by_user_id: null,
      status_changed_by_name: null,
      status_events: [],
    }))
    const state = { failCreate: false, failList: false, calls: [] }
    await context.route("**/api/v1/**", async (route) => {
      const request = route.request()
      const url = new URL(request.url())
      const pathname = url.pathname
      const method = request.method()
      const body = request.postDataJSON()
      state.calls.push({ pathname, method, body })
      const reply = (data, status = 200, meta) =>
        route.fulfill({
          status,
          contentType: "application/json",
          body: JSON.stringify(
            status >= 400
              ? { detail: data }
              : {
                  success: true,
                  data,
                  ...(meta ? { meta } : {}),
                }
          ),
        })
      const list = (items) => {
        const pageNumber = Number(url.searchParams.get("page") || 1)
        const size = Number(url.searchParams.get("page_size") || 10)
        return reply(
          items.slice((pageNumber - 1) * size, pageNumber * size),
          200,
          {
            page: pageNumber,
            page_size: size,
            total_items: items.length,
            total_pages: Math.ceil(items.length / size),
            has_next: pageNumber * size < items.length,
            has_previous: pageNumber > 1,
          }
        )
      }
      if (method === "OPTIONS") return reply(null)
      if (pathname.endsWith("/auth/refresh"))
        return reply({
          access_token: "test-fixture-token",
          token_type: "bearer",
          expires_in: 900,
        })
      if (pathname.endsWith("/auth/me")) return reply(user)
      if (pathname.endsWith("/notifications/stream"))
        return reply("Disabled in fixture", 403)
      if (pathname.endsWith("/notifications/unread-count"))
        return reply({ count: 0 })
      if (pathname.endsWith("/onboarding/options"))
        return reply({ membership_requires_verification: false })
      if (pathname.endsWith("/organization-types")) return reply([])
      const base = admin ? "/api/v1/admin/testimonials" : "/api/v1/testimonials"
      if (pathname === base && method === "POST") {
        if (state.failCreate) return reply("Submission failed. Try again.", 503)
        assert.deepEqual(Object.keys(body).sort(), [
          "experience_description",
          "lessons_learned",
          "related_activity",
          "title",
        ])
        const record = {
          ...records[0],
          ...body,
          id: uid(99),
          status: "PENDING",
        }
        records.unshift(record)
        return reply(record, 201)
      }
      if (pathname === base) {
        if (state.failList) return reply("Testimonials unavailable", 503)
        const search = url.searchParams.get("search") || ""
        const status = url.searchParams.get("status")
        const activity = (url.searchParams.get("related_activity") || "")
          .trim()
          .toLowerCase()
        return list(
          records.filter(
            (record) =>
              record.title.includes(search) &&
              (!activity ||
                record.related_activity?.toLowerCase().includes(activity)) &&
              (!status || record.status === status)
          )
        )
      }
      if (pathname.startsWith(`${base}/`)) {
        const [id, action] = pathname.slice(base.length + 1).split("/")
        const record = records.find((item) => item.id === id)
        if (!record) return reply("Not found", 404)
        if (method === "DELETE") {
          assert.ok(!admin)
          records.splice(records.indexOf(record), 1)
          return route.fulfill({ status: 204 })
        }
        if (action) {
          assert.ok(admin)
          record.status = {
            publish: "PUBLISHED",
            reject: "REJECTED",
            unpublish: "UNPUBLISHED",
          }[action]
        }
        return reply(record)
      }
      if (pathname.includes("testimonials")) return reply("Not permitted", 403)
      return list([])
    })
    return { context, page, state, records }
  }

  try {
    for (const role of [
      "VOLUNTEER",
      "CLUSTER_COORDINATOR",
      "DZONGKHAG_COORDINATOR",
    ]) {
      const { context, page, state } = await session(role)
      await page.goto(`${origin}/dashboard/testimonials/mine`)
      await page.waitForURL("**/dashboard/testimonials/mine")
      await page
        .getByRole("heading", { name: "My Testimonials", exact: true })
        .waitFor()
      await page
        .getByRole("link", { name: "Experience PENDING", exact: true })
        .waitFor()
      await page
        .getByRole("button", { name: "Submit testimonial", exact: true })
        .click()
      await page
        .getByRole("textbox", { name: "Testimonial Title", exact: true })
        .fill(`My ${role} experience`)
      await page
        .getByRole("textbox", { name: "Experience / Description", exact: true })
        .fill("I helped my community.")
      await page
        .getByRole("textbox", { name: "Lessons Learned", exact: true })
        .fill("Teamwork matters.")
      if (role === "VOLUNTEER") {
        state.failCreate = true
        await page.getByRole("button", { name: "Submit", exact: true }).click()
        await page.locator("form [role=alert]").waitFor()
        assert.equal(
          await page
            .getByRole("textbox", { name: "Testimonial Title", exact: true })
            .inputValue(),
          `My ${role} experience`
        )
        state.failCreate = false
      }
      await page.getByRole("button", { name: "Submit", exact: true }).click()
      const submitted = page.getByRole("link", {
        name: `My ${role} experience`,
        exact: true,
      })
      await submitted.waitFor()
      assert.ok(
        await submitted
          .locator("xpath=ancestor::tr")
          .getByText("Pending", { exact: true })
          .isVisible()
      )
      assert.equal(
        state.calls.findLast((call) => call.method === "POST").body
          .related_activity,
        null
      )
      await page.screenshot({
        path: path.join(output, `${role.toLowerCase()}-desktop.png`),
        fullPage: true,
      })
      await submitted.click()
      await page.getByRole("heading", { name: "Testimonial Details" }).waitFor()
      assert.equal(
        await page
          .getByRole("button", { name: /^(Publish|Reject|Unpublish)$/ })
          .count(),
        0
      )
      await page.getByRole("button", { name: "Back", exact: true }).click()
      await page.waitForURL("**/dashboard/testimonials/mine")
      await page.getByLabel("Status", { exact: true }).click()
      await page.getByRole("option", { name: "Rejected", exact: true }).click()
      await page
        .getByRole("link", { name: "Experience REJECTED", exact: true })
        .waitFor()
      await page
        .getByRole("link", { name: "Experience PUBLISHED", exact: true })
        .waitFor({ state: "hidden" })
      await page
        .getByLabel("Related activity", { exact: true })
        .fill("No such activity")
      await page
        .getByRole("heading", { name: "No matching results", exact: true })
        .waitFor()
      await page
        .getByRole("button", { name: "Clear filters", exact: true })
        .click()
      await submitted.waitFor()
      assert.equal(
        await page.getByLabel("Related activity", { exact: true }).inputValue(),
        ""
      )
      assert.equal(
        state.calls.filter((call) =>
          call.pathname.startsWith("/api/v1/admin/testimonials")
        ).length,
        0
      )
      await submitted.click()
      await page
        .getByRole("button", { name: "Other actions", exact: true })
        .click()
      await page
        .getByRole("menuitem", { name: "Delete testimonial", exact: true })
        .click()
      let deletionDialog = page.getByRole("alertdialog")
      await deletionDialog
        .getByRole("button", { name: "Cancel", exact: true })
        .click()
      assert.equal(
        state.calls.filter((call) => call.method === "DELETE").length,
        0
      )
      await page
        .getByRole("button", { name: "Other actions", exact: true })
        .click()
      await page
        .getByRole("menuitem", { name: "Delete testimonial", exact: true })
        .click()
      deletionDialog = page.getByRole("alertdialog")
      await deletionDialog
        .getByRole("button", { name: "Delete testimonial", exact: true })
        .click()
      await page.waitForURL("**/dashboard/testimonials/mine")
      await submitted.waitFor({ state: "hidden" })
      assert.equal(
        state.calls.filter((call) => call.method === "DELETE").length,
        1
      )
      await context.close()
      console.log(
        `${role}: submission, filters, detail, delete confirmation/cancel and return to list passed`
      )
    }
    const mobile = await session("VOLUNTEER", 390)
    await mobile.page.goto(`${origin}/dashboard/testimonials/mine`)
    await mobile.page
      .getByRole("link", { name: "Experience PENDING", exact: true })
      .waitFor()
    assert.ok(
      await mobile.page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth
      )
    )
    await mobile.page.screenshot({
      path: path.join(output, "volunteer-mobile.png"),
      fullPage: true,
    })
    await mobile.page
      .getByRole("link", { name: "Experience PENDING", exact: true })
      .click()
    await mobile.page
      .getByRole("button", { name: "Other actions", exact: true })
      .click()
    await mobile.page
      .getByRole("menuitem", { name: "Delete testimonial", exact: true })
      .click()
    const mobileDialog = mobile.page.getByRole("alertdialog")
    await mobileDialog.waitFor()
    const dialogBounds = await mobileDialog.boundingBox()
    assert.ok(
      dialogBounds &&
        dialogBounds.x >= 0 &&
        dialogBounds.x + dialogBounds.width <= 390
    )
    await mobile.page.screenshot({
      path: path.join(output, "volunteer-delete-mobile.png"),
      fullPage: true,
    })
    await mobileDialog
      .getByRole("button", { name: "Cancel", exact: true })
      .click()
    assert.equal(
      mobile.state.calls.filter((call) => call.method === "DELETE").length,
      0
    )
    await mobile.context.close()

    const denied = await session("VOLUNTEER", 1440, [])
    await denied.page.goto(`${origin}/dashboard/testimonials/mine`)
    await denied.page
      .getByRole("heading", { name: "You don't have access to this page" })
      .waitFor()
    assert.equal(
      denied.state.calls.filter((call) =>
        call.pathname.includes("testimonials")
      ).length,
      0
    )
    await denied.context.close()

    const admin = await session("ADMIN")
    await admin.page.goto(`${origin}/dashboard/testimonials`)
    await admin.page
      .getByRole("link", { name: "Experience PENDING", exact: true })
      .click()
    await admin.page
      .getByRole("button", { name: "Publish", exact: true })
      .click()
    await admin.page
      .getByRole("button", { name: "Other actions", exact: true })
      .click()
    await admin.page
      .getByRole("menuitem", { name: "Unpublish", exact: true })
      .click()
    await admin.page.getByText("Unpublished", { exact: true }).waitFor()
    await admin.context.close()
    assert.deepEqual(errors, [])
    console.log(
      "Mobile layout, permission denial, admin moderation, and browser errors passed"
    )
    console.log(`Screenshots: ${output}`)
  } finally {
    await browser.close()
  }
}

main().catch((error) => {
  console.error(error)
  process.exitCode = 1
})
