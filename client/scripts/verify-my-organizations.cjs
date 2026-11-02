// Synthetic browser coverage; never sends real memberships, files or emails.
const assert = require("node:assert/strict")
const fs = require("node:fs")
const path = require("node:path")
const { chromium } = require("@playwright/test")
const web = process.env.PROFILE_TEST_WEB || "http://127.0.0.1:3000"
const output = path.resolve(__dirname, "../test-results/my-organizations")
let checks = 0
function check(value, message) {
  assert(value, message)
  checks++
}

async function main() {
  fs.mkdirSync(output, { recursive: true })
  const browser = await chromium.launch({ channel: "chrome", headless: true })
  try {
    for (const width of process.env.PROFILE_TEST_WIDTH
      ? [Number(process.env.PROFILE_TEST_WIDTH)]
      : [1440, 768, 320]) {
      const identity = {
        id: "10000000-0000-4000-8000-000000000001",
        email: "owner@example.test",
        username: "owner",
        first_name: "Pema",
        last_name: "Dorji",
        full_name: "Pema Dorji",
        status: "ACTIVE",
        permissions: ["profile.read", "profile.update", "files.upload"],
      }
      const date = "2026-10-30T12:00:00Z"
      const members = Array.from({ length: 23 }, (_, i) => ({
        id: `membership-${i}`,
        organization_id: `organization-${i}`,
        organization_name: i
          ? `Community institution ${String(i).padStart(2, "0")}`
          : "Gyalpozhing College of Information Technology",
        status: i ? "PENDING" : "ACTIVE",
        is_primary: i === 0,
        created_at: date,
        updated_at: date,
        joined_at: i ? null : date,
        left_at: null,
        review_comment: null,
        reviewed_at: null,
      }))
      const proposals = Array.from({ length: 23 }, (_, i) => ({
        id: `request-${i}`,
        organization_name: `Requested institution ${String(i).padStart(2, "0")}`,
        organization_type_id: "school",
        country_id: null,
        location_id: null,
        logo_file_id: null,
        supporting_file_id: null,
        email: "office@example.test",
        phone: null,
        registration_number: null,
        status: i ? "PENDING" : "REVISION_REQUIRED",
        review_comment: i
          ? null
          : "Please correct the institution name and confirm the address before resubmitting.",
        submitted_at: date,
        reviewed_at: i ? null : date,
        actions: i
          ? []
          : [
              {
                id: "review",
                action: "REVISION_REQUESTED",
                comment:
                  "Please correct the institution name and confirm the address before resubmitting.",
                created_at: date,
                actor_user_id: null,
              },
            ],
      }))
      const portfolio = {
        account: identity,
        roles: [{ id: "volunteer", code: "VOLUNTEER", name: "Volunteer" }],
        profile: {
          first_name: "Pema",
          last_name: "Dorji",
          date_of_birth: "2000-01-01",
          gender: "OTHER",
          phone: "+97517123456",
          marital_status: null,
          address_text: null,
          country_id: null,
          location_id: null,
        },
        participation: null,
        country: null,
        location_path: [],
        membership: {
          organization_id: "organization-0",
          organization_name: members[0].organization_name,
          status: "ACTIVE",
        },
        organization_setup: {
          complete: true,
          required: true,
          pending_request_id: null,
          pending_request_name: null,
        },
        eligibility: {
          profile_complete: true,
          consent_required: true,
          consent_status: "PENDING",
          organization_membership_status: "ACTIVE",
          eligible_for_participation: false,
          blocking_reasons: [],
        },
        organization_assignments: [],
        administrative_area_assignments: [],
      }
      const context = await browser.newContext({
        viewport: { width, height: 1000 },
        reducedMotion: "reduce",
      })
      const unexpected = [],
        errors = [],
        pages = []
      let failedLeave = false
      await context.route("**/api/v1/**", async (route) => {
        const req = route.request(),
          url = new URL(req.url()),
          p = url.pathname
        let data
        if (p === "/api/v1/auth/refresh")
          data = { access_token: "synthetic-owner-access" }
        else if (p === "/api/v1/auth/me") data = identity
        else if (p === "/api/v1/me/portfolio") data = portfolio
        else if (p === "/api/v1/me/notifications/unread-count")
          data = { count: 0 }
        else if (
          [
            "/api/v1/locations/countries",
            "/api/v1/organization-types",
            "/api/v1/public/qualifications",
            "/api/v1/public/volunteer-terms",
          ].includes(p)
        )
          data = []
        else if (p === "/api/v1/onboarding/options")
          data = {
            consent_policy: "ALL",
            consent_age_threshold: 18,
            allow_independent_volunteers: false,
            membership_requires_verification: true,
          }
        else if (p === "/api/v1/me/notifications/stream")
          return route.fulfill({
            contentType: "text/event-stream",
            body: ": connected\n\n",
          })
        else if (
          p === "/api/v1/me/organization-memberships" ||
          p === "/api/v1/me/organization-registration-requests"
        ) {
          const page = Number(url.searchParams.get("page")),
            size = Number(url.searchParams.get("page_size"))
          check(size === 20, "Owner lists request bounded pages")
          const current = url.searchParams.get("current") === "true"
          const rows = p.endsWith("memberships")
            ? members.filter(
                (row) => current === ["PENDING", "ACTIVE"].includes(row.status)
              )
            : proposals
          pages.push(`${p}:${page}`)
          return route.fulfill({
            json: {
              success: true,
              data: rows.slice((page - 1) * size, page * size),
              meta: {
                page,
                page_size: size,
                total_items: rows.length,
                total_pages: Math.ceil(rows.length / size),
                has_next: page * size < rows.length,
                has_previous: page > 1,
              },
            },
          })
        } else if (
          p === "/api/v1/me/organization-memberships/membership-0/leave"
        ) {
          if (!failedLeave) {
            failedLeave = true
            return route.fulfill({
              status: 503,
              json: { detail: "Leave temporarily unavailable" },
            })
          }
          members[0].status = "LEFT"
          members[0].is_primary = false
          members[0].left_at = date
          data = members[0]
        } else if (
          p === "/api/v1/me/organization-registration-requests/request-0"
        )
          data = proposals[0]
        else if (
          p === "/api/v1/me/organization-registration-requests/request-0/cancel"
        ) {
          proposals[0].status = "CANCELLED"
          data = proposals[0]
        } else if (p === "/api/v1/me/volunteer-consent")
          data = {
            id: "consent",
            status: "PENDING",
            guardian_name: "Parent",
            document_file_id: "file",
            submitted_at: date,
            actions: [],
          }
        else {
          unexpected.push(p)
          return route.fulfill({
            status: 500,
            json: { detail: "Unexpected fixture request" },
          })
        }
        return route.fulfill({
          json: {
            success: true,
            data,
            ...(Array.isArray(data)
              ? {
                  meta: {
                    page: 1,
                    page_size: 100,
                    total_items: data.length,
                    total_pages: data.length ? 1 : 0,
                    has_next: false,
                    has_previous: false,
                  },
                }
              : {}),
          },
        })
      })
      const page = await context.newPage()
      page.setDefaultNavigationTimeout(60_000)
      page.on("pageerror", (error) => errors.push(error.message))
      page.on("console", (message) => {
        if (
          message.type() === "error" &&
          !message.text().includes("Failed to load resource")
        )
          errors.push(message.text())
      })
      async function snapshot(name) {
        check(
          await page.evaluate(
            () => document.documentElement.scrollWidth <= window.innerWidth + 1
          ),
          `${name} fits ${width}px viewport`
        )
        await page.screenshot({
          path: path.join(output, `${name}-${width}.png`),
          fullPage: true,
          animations: "disabled",
        })
      }
      await page.goto(`${web}/dashboard/my-organizations`, {
        waitUntil: "domcontentloaded",
      })
      await page
        .getByRole("cell", { name: members[0].organization_name, exact: true })
        .waitFor()
      check(
        await page
          .getByRole("table", { name: "Organization memberships", exact: true })
          .isVisible(),
        "Memberships use the shared table design"
      )
      check(
        await page
          .getByRole("columnheader", { name: "Action", exact: true })
          .isVisible(),
        "Table exposes the action column"
      )
      await snapshot("memberships")
      await page
        .getByRole("button", { name: "Go to next page", exact: true })
        .click()
      await page
        .getByRole("cell", { name: "Community institution 22", exact: true })
        .waitFor()
      check(
        pages.some((value) => value.endsWith("memberships:2")),
        "Membership pagination reaches the API"
      )
      await page
        .getByRole("button", { name: "Go to first page", exact: true })
        .press("Enter")
      await page
        .getByRole("button", {
          name: `Actions for ${members[0].organization_name}`,
          exact: true,
        })
        .click()
      await page
        .getByRole("menuitem", { name: "Leave organization", exact: true })
        .click()
      await page
        .getByRole("alertdialog")
        .getByRole("button", { name: "Confirm", exact: true })
        .click()
      await page
        .getByRole("alertdialog")
        .getByRole("alert")
        .filter({ hasText: "Leave temporarily unavailable" })
        .waitFor()
      check(
        await page.getByRole("alertdialog").isVisible(),
        "Leave failure retains the confirmation and retry"
      )
      await page
        .getByRole("alertdialog")
        .getByRole("button", { name: "Confirm", exact: true })
        .click()
      await page
        .getByRole("cell", { name: members[0].organization_name, exact: true })
        .waitFor({ state: "hidden" })
      await page.getByRole("tab", { name: "Requests", exact: true }).click()
      await page
        .getByRole("cell", {
          name: proposals[0].organization_name,
          exact: true,
        })
        .waitFor()
      check(
        await page
          .getByRole("table", { name: "Organization requests", exact: true })
          .isVisible(),
        "Requests use the shared table design"
      )
      await snapshot("requests")
      await page
        .getByRole("button", { name: "Go to next page", exact: true })
        .click()
      await page
        .getByRole("cell", { name: "Requested institution 22", exact: true })
        .waitFor()
      check(
        pages.some((value) => value.endsWith("registration-requests:2")),
        "Request pagination reaches the API"
      )
      await page
        .getByRole("button", { name: "Go to first page", exact: true })
        .press("Enter")
      await page
        .getByRole("cell", { name: "Requested institution 00", exact: true })
        .waitFor()
      await page
        .getByRole("link", {
          name: proposals[0].organization_name,
          exact: true,
        })
        .click()
      try {
        await page
          .getByRole("heading", { name: "Review feedback", exact: true })
          .waitFor({ timeout: 60_000 })
      } catch (error) {
        await page.screenshot({
          path: path.join(output, `failure-${width}.png`),
          fullPage: true,
        })
        console.error({
          url: page.url(),
          body: (await page.locator("body").innerText()).slice(0, 1800),
          unexpected,
          errors,
        })
        throw error
      }
      await snapshot("request-detail")
      await page
        .getByRole("button", { name: "Cancel request", exact: true })
        .click()
      await page
        .getByRole("alertdialog")
        .getByRole("button", { name: "Cancel request", exact: true })
        .click()
      await page.getByText("Cancelled", { exact: true }).waitFor()
      check(
        await page
          .getByRole("heading", { name: "Request history", exact: true })
          .isVisible(),
        "Cancelled requests retain their review history"
      )
      await page.goto(`${web}/dashboard/profile/participation`, {
        waitUntil: "domcontentloaded",
      })
      await page
        .getByText("Your consent was sent and is awaiting review.")
        .waitFor()
      check(
        (await page
          .getByText("Organization approval", { exact: true })
          .count()) === 0,
        "Consent editor has no duplicated organization approval"
      )
      await snapshot("guardian-consent")
      await page.goto(`${web}/dashboard/profile`, {
        waitUntil: "domcontentloaded",
      })
      await page
        .getByRole("heading", { name: "Guardian consent", exact: true })
        .waitFor()
      check(
        (await page
          .getByRole("link", { name: "Manage organizations", exact: true })
          .getAttribute("href")) === "/dashboard/my-organizations",
        "Profile opens the owner organization workspace"
      )
      check(
        (await page
          .getByRole("heading", { name: "Participation", exact: true })
          .count()) === 0,
        "Profile replaces duplicated participation card"
      )
      await snapshot("profile")
      check(
        !unexpected.length,
        `No unexpected API requests: ${unexpected.join(", ")}`
      )
      check(!errors.length, `No browser errors: ${errors.join(", ")}`)
      await context.close()
    }
  } finally {
    await browser.close()
  }
  console.log(`${checks} owner organization browser checks passed`)
}
main().catch((error) => {
  console.error(error)
  process.exitCode = 1
})
