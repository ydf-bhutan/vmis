// Browser integration with synthetic API fixtures; never contacts a real backend.
const assert = require("node:assert/strict")
const fs = require("node:fs")
const path = require("node:path")
const { chromium, expect } = require("@playwright/test")

const web = process.env.REGISTRATION_TEST_WEB || "http://127.0.0.1:3000"
const output = path.resolve(__dirname, "../test-results/registration-countries")

async function main() {
  fs.mkdirSync(output, { recursive: true })
  const browser = await chromium.launch({
    channel: process.env.PLAYWRIGHT_CHANNEL || "chrome",
  })
  const errors = []
  const results = []
  try {
    for (const { width, height } of [
      { width: 320, height: 568 },
      { width: 390, height: 420 },
      { width: 320, height: 900 },
      { width: 390, height: 900 },
      { width: 768, height: 900 },
      { width: 1440, height: 900 },
    ]) {
      const context = await browser.newContext({
        viewport: { width, height },
      })
      try {
        const page = await context.newPage()
        const identity = {
          id: "phone-fixture",
          email: "phone@example.test",
          username: "vmis_phone",
          permissions: [],
          status: "ACTIVE",
        }
        const profile = {
          first_name: "",
          middle_name: null,
          last_name: null,
          phone: null,
          gender: null,
          date_of_birth: null,
          country_id: null,
          location_id: null,
        }
        page.on("pageerror", (error) => errors.push(error.message))
        await context.route("**/api/v1/**", async (route) => {
          const pathname = new URL(route.request().url()).pathname
          const envelope = (data) => ({ success: true, message: null, data })
          let body
          let status = 200
          if (pathname === "/api/v1/auth/refresh") {
            body = envelope({ access_token: "phone-fixture-access" })
          } else if (pathname === "/api/v1/auth/me") {
            body = envelope(identity)
          } else if (pathname === "/api/v1/me/account") {
            body = envelope({
              account: identity,
              profile,
              country: null,
              location_path: [],
              membership: null,
              volunteer_profile: null,
              email_verified_at: new Date().toISOString(),
            })
          } else if (pathname === "/api/v1/me/onboarding-status") {
            body = envelope({
              account: { created: true, email_verified: true },
              volunteer: {
                volunteer_role: true,
                eligible_for_participation: false,
                blocking_reasons: ["PROFILE_INCOMPLETE"],
                organization_membership_status: null,
                consent_status: null,
              },
            })
          } else if (
            pathname === "/api/v1/me/profile" &&
            route.request().method() === "PATCH"
          ) {
            Object.assign(profile, route.request().postDataJSON())
            body = envelope(profile)
          } else if (pathname === "/api/v1/me/volunteer-consent") {
            status = 404
            body = { detail: "No synthetic consent" }
          } else if (pathname === "/api/v1/me/notifications/unread-count") {
            body = envelope({ count: 0 })
          } else if (pathname === "/api/v1/me/notifications/stream") {
            return route.fulfill({
              status: 200,
              contentType: "text/event-stream",
              body: ": connected\n\n",
            })
          } else if (pathname === "/api/v1/onboarding/options") {
            body = envelope({
              consent_policy: "NONE",
              consent_age_threshold: 18,
              allow_independent_volunteers: true,
            })
          } else if (pathname === "/api/v1/organization-types") {
            body = envelope([])
          } else if (
            [
              "/api/v1/locations/countries",
              "/api/v1/public/qualifications",
              "/api/v1/public/volunteer-terms",
              "/api/v1/me/organization-registration-requests",
            ].includes(pathname)
          ) {
            body = {
              ...envelope([]),
              meta: {
                page: 1,
                page_size: 100,
                total_items: 0,
                total_pages: 0,
                has_next: false,
                has_previous: false,
              },
            }
          } else {
            errors.push(`Unexpected API request: ${pathname}`)
            return route.abort()
          }
          await route.fulfill({
            status,
            contentType: "application/json",
            body: JSON.stringify(body),
          })
        })
        await page.goto(`${web}/dashboard/participation-setup`)
        const phone = page.locator("#phone")
        await phone.fill("17123456")
        const trigger = page.locator("#phone-country")
        const open = async () => {
          await trigger.click()
          await expect(
            page.getByRole("combobox", { name: "Phone number country search" })
          ).toBeVisible()
        }
        await open()
        const popup = page.locator('[data-slot="combobox-content"]')
        const list = page.locator('[data-slot="combobox-list"]')
        const options = list.getByRole("option")
        const search = page.getByRole("combobox", {
          name: "Phone number country search",
        })
        await expect(options).toHaveCount(20)
        const bounds = await list.evaluate((element) => ({
          height: element.clientHeight,
          content: element.scrollHeight,
          overflow: getComputedStyle(element).overflowY,
        }))
        assert(
          bounds.height > 0 && bounds.content > bounds.height,
          `Country list must scroll at ${width}px: ${JSON.stringify(bounds)}`
        )
        assert.equal(bounds.overflow, "auto")
        await page
          .getByRole("button", { name: "Load more", exact: true })
          .click()
        await expect(options).toHaveCount(40)
        const beforeScroll = await page.evaluate(() => window.scrollY)
        await list.hover()
        await page.mouse.wheel(0, 4000)
        await expect.poll(() => options.count()).toBeGreaterThan(40)
        assert(
          Math.abs((await page.evaluate(() => window.scrollY)) - beforeScroll) <
            2,
          "Wheel must scroll the country list instead of the page"
        )

        await search.fill("aland islands")
        await expect(options).toHaveCount(1)
        await expect(options.first()).toContainText("Åland Islands")
        await search.fill("+975")
        await expect(options).toHaveCount(1)
        await expect(options.first()).toContainText("Bhutan")
        await search.fill("no-such-country")
        await expect(options).toHaveCount(0)
        await expect(
          page.getByText("No country matches your search.")
        ).toBeVisible()
        await search.fill("Zimbabwe")
        await expect(options).toHaveCount(1)
        await options.first().click()
        await expect(trigger).toHaveAccessibleName(/Zimbabwe \+263/)
        await expect(phone).toHaveValue("17123456")
        await expect(phone).toBeFocused()

        await open()
        await expect(options).toHaveCount(20)
        await expect(options.first()).toContainText("Zimbabwe")
        for (let index = 0; index < 20; index++) await search.press("ArrowDown")
        await expect.poll(() => options.count()).toBeGreaterThan(20)
        // Search reset also returns pagination and scroll position to page one.
        await search.fill("a")
        await search.fill("")
        await expect(options).toHaveCount(20)
        assert.equal(await list.evaluate((element) => element.scrollTop), 0)
        for (let pageNumber = 0; pageNumber < 20; pageNumber++) {
          const more = page.getByRole("button", {
            name: "Load more",
            exact: true,
          })
          if (!(await more.count())) break
          await more.click()
        }
        const total = await options.count()
        assert(total > 200, `All countries must remain reachable: ${total}`)
        const labels = await options.allTextContents()
        assert.equal(
          new Set(labels).size,
          total,
          "Country pages must not duplicate options"
        )
        await expect(popup.getByRole("status")).toHaveText(
          `${total} of ${total} countries`
        )
        const popupBounds = await popup.boundingBox()
        assert(
          popupBounds.x >= 0 && popupBounds.x + popupBounds.width <= width + 1,
          "Popup must fit the viewport"
        )
        assert(
          popupBounds.y >= 0 &&
            popupBounds.y + popupBounds.height <= height + 1,
          "Popup height must fit the viewport"
        )
        assert(
          await page.evaluate(
            () => document.documentElement.scrollWidth <= window.innerWidth
          ),
          "Page must not overflow horizontally"
        )
        await page.screenshot({
          path: path.join(output, `countries-${width}-${height}.png`),
        })
        // Validation must retain country identity when calling codes are shared.
        await search.fill("Bhutan")
        await options.first().click()
        await phone.fill("11111111")
        await phone.press("Tab")
        await expect(page.locator("#phone-error")).toContainText(
          "Bhutan (+975)"
        )
        await expect(phone).toHaveAttribute("aria-describedby", "phone-error")
        await page.locator("#phone-error").scrollIntoViewIfNeeded()
        await page.screenshot({
          path: path.join(output, `phone-validation-${width}-${height}.png`),
        })
        await phone.fill("17123456")
        await phone.press("Tab")
        await expect(phone).toHaveAttribute("aria-invalid", "false")
        await open()
        await search.fill("United States")
        await options.first().click()
        await phone.fill("4165550123")
        await phone.press("Tab")
        await expect(page.locator("#phone-error")).toContainText(
          "United States (+1)"
        )
        // Native scrolling keeps the unrelated form selectors stable while
        // checking step validation; Lenis containment was checked above.
        await page.emulateMedia({ reducedMotion: "reduce" })
        await page.waitForFunction(
          () => !document.documentElement.classList.contains("lenis")
        )
        await page.locator("#firstName").fill("Synthetic")
        await page.locator("#gender").click()
        await page.getByRole("option", { name: "Other", exact: true }).click()
        await expect(page.locator("#gender")).toContainText("Other")
        await page.locator("#dateOfBirth").fill("2010-01-01")
        await page
          .getByRole("button", { name: "Save and continue", exact: true })
          .click()
        await expect(page.locator("#phone-error")).toContainText(
          "United States (+1)"
        )
        await expect(
          page.getByRole("heading", {
            name: "Tell us about yourself.",
            exact: true,
          })
        ).toBeVisible()
        await open()
        await search.fill("Canada")
        await expect(options).toHaveCount(1)
        await options.first().click()
        await expect(phone).toHaveAttribute("aria-invalid", "false")
        await phone.fill("+919876543210")
        await expect(trigger).toHaveAccessibleName(/India \+91/)
        await phone.fill("")
        await expect(trigger).toHaveAccessibleName(/India \+91/)
        await phone.fill("9876543210")
        await phone.press("Tab")
        await expect(phone).toHaveAttribute("aria-invalid", "false")
        await page
          .getByRole("button", { name: "Save and continue", exact: true })
          .click()
        await expect(
          page.getByRole("heading", {
            name: "Connect with your local network.",
            exact: true,
          })
        ).toBeVisible()
        results.push({ width, height, total, scroll: bounds })
      } finally {
        await context.close()
      }
    }
    assert.deepEqual(errors, [], "Browser and fixture errors")
    console.log(JSON.stringify({ passed: true, results }, null, 2))
  } finally {
    await browser.close()
  }
}

main().catch((error) => {
  console.error(error)
  process.exitCode = 1
})
