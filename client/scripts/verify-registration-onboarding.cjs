const assert = require("node:assert/strict")
const path = require("node:path")
const fs = require("node:fs")
const { chromium } = require("@playwright/test")
const web = process.env.REGISTRATION_TEST_WEB || "http://127.0.0.1:3000"
const output = path.resolve(
  __dirname,
  "../test-results/registration-onboarding"
)
const ids = {
  user: "00000000-0000-4000-8000-000000000001",
  country: "00000000-0000-4000-8000-000000000002",
  district: "00000000-0000-4000-8000-000000000003",
  org: "00000000-0000-4000-8000-000000000004",
  term: "00000000-0000-4000-8000-000000000005",
}
const meta = {
  page: 1,
  page_size: 100,
  total_items: 1,
  total_pages: 1,
  has_next: false,
  has_previous: false,
}
async function main() {
  fs.mkdirSync(output, { recursive: true })
  const browser = await chromium.launch({ channel: "chrome", headless: true })
  let checks = 0
  const check = (x, message) => {
    assert(x, message)
    checks++
  }
  try {
    for (const width of [1440, 768, 320]) {
      let verified = false,
        created = 0,
        otp = 0,
        membership = null
      let releaseLoading = () => {}
      let pendingVerification = false
      let currentChallenge = null
      let holdNextRefresh = false
      let loadingGate = Promise.resolve()
      const errors = [],
        unexpected = [],
        patches = []
      const profile = {
        first_name: "Test",
        middle_name: null,
        last_name: null,
        date_of_birth: null,
        gender: null,
        phone: null,
        country_id: null,
        location_id: null,
        qualification_id: null,
        marital_status: null,
        address_text: null,
      }
      const identity = {
        id: ids.user,
        email: "new@example.test",
        username: "vmis_generated",
        first_name: "Test",
        status: "ACTIVE",
        roles: [],
        permissions: ["profile.read", "profile.update", "activities.read"],
      }
      const context = await browser.newContext({
        viewport: { width, height: 1100 },
        reducedMotion: "reduce",
      })
      await context.route("**/api/v1/**", async (route) => {
        const req = route.request(),
          p = new URL(req.url()).pathname,
          m = req.method()
        let data = []
        if (p === "/api/v1/auth/me") {
          if (!verified)
            return route.fulfill({
              status: 401,
              json: { detail: "Verify email" },
            })
          data = identity
        } else if (p === "/api/v1/auth/refresh") {
          if (holdNextRefresh) {
            holdNextRefresh = false
            await loadingGate
          }
          if (!verified)
            return route.fulfill({
              status: 401,
              json: { detail: "No session" },
            })
          data = { access_token: "fixture-access" }
        } else if (p === "/api/v1/volunteers/register") {
          const body = req.postDataJSON()
          check(
            !("username" in body) && !("mode" in body),
            "Signup has no username or account-mode flag"
          )
          created++
          data = identity
        } else if (p === "/api/v1/auth/login") {
          if (!verified)
            return route.fulfill({
              status: 403,
              json: {
                detail: {
                  code: "EMAIL_VERIFICATION_REQUIRED",
                  message: "Verify email",
                },
              },
            })
          data = { access_token: "fixture-access" }
        } else if (p === "/api/v1/auth/email-verification/resume") {
          data = pendingVerification
            ? {
                user_id: ids.user,
                email: identity.email,
                verification_token: "limited-fixture",
                challenge: currentChallenge,
              }
            : null
        } else if (p === "/api/v1/auth/email-verification/session") {
          pendingVerification = m !== "DELETE"
          data = {
            user_id: ids.user,
            email: identity.email,
            verification_token: "limited-fixture",
          }
        } else if (p === "/api/v1/auth/email-verification/request") {
          otp++
          check(
            req.headers().authorization === "Bearer limited-fixture",
            "OTP credential restricted"
          )
          data = {
            verification_id: "challenge",
            expires_at: new Date(Date.now() + 600000).toISOString(),
            resend_available_at: new Date(Date.now() + 60000).toISOString(),
            email_verified: false,
          }
          currentChallenge = data
        } else if (p === "/api/v1/auth/email-verification/confirm") {
          check(
            req.postDataJSON().code === "001234",
            "OTP leading zeroes preserved"
          )
          verified = true
          pendingVerification = false
          data = { email_verified: true }
        } else if (p === "/api/v1/me/account")
          data = {
            account: identity,
            profile,
            roles: [
              { id: "volunteer-role", code: "VOLUNTEER", name: "Volunteer" },
            ],
            volunteer_profile: null,
            membership,
            country: profile.country_id
              ? { id: ids.country, iso2: "BT", name: "Bhutan" }
              : null,
            location_path: profile.location_id
              ? [{ id: ids.district, name: "Thimphu", type_code: "DZONGKHAG" }]
              : [],
            email_verified_at: new Date().toISOString(),
          }
        else if (p === "/api/v1/me/onboarding-status")
          data = {
            account: { created: true, email_verified: true },
            profile: { complete: !!profile.date_of_birth },
            volunteer: {
              volunteer_role: true,
              profile_complete: !!profile.date_of_birth,
              consent_required: false,
              consent_status: null,
              organization_membership_status: membership?.status ?? null,
              eligible_for_participation: false,
              blocking_reasons: [
                ...(!profile.date_of_birth ? ["PROFILE_INCOMPLETE"] : []),
                "ORGANIZATION_MEMBERSHIP_NOT_ACTIVE",
              ],
            },
            coordinator_applications: [],
          }
        else if (p === "/api/v1/me/profile" && m === "PATCH") {
          const body = req.postDataJSON()
          patches.push(body)
          Object.assign(profile, body)
          data = profile
        } else if (p === "/api/v1/me/coordinator-applications") data = []
        else if (p === "/api/v1/me/coordinator-application-drafts") data = []
        else if (p === "/api/v1/me/organization-registration-requests")
          data = []
        else if (p === "/api/v1/me/volunteer-consent")
          return route.fulfill({ status: 404, json: { detail: "No consent" } })
        else if (p === "/api/v1/me/organization-memberships") {
          if (m === "POST")
            membership = {
              id: "membership",
              organization_id: ids.org,
              organization_name: "Approved School",
              status: "PENDING",
              is_primary: true,
            }
          data = m === "POST" ? membership : membership ? [membership] : []
        } else if (p === "/api/v1/locations/countries")
          data = [
            {
              id: ids.country,
              iso2: "BT",
              name: "Bhutan",
              structured_locations_enabled: true,
            },
          ]
        else if (p === "/api/v1/locations/areas")
          data = [{ id: ids.district, name: "Thimphu" }]
        else if (p === `/api/v1/locations/${ids.district}/children`) data = []
        else if (p === "/api/v1/organizations")
          data = [
            {
              id: ids.org,
              name: "Approved School",
              country_id: ids.country,
              location_id: ids.district,
              status: "ACTIVE",
            },
          ]
        else if (p === "/api/v1/onboarding/options")
          data = {
            consent_policy: "NONE",
            consent_age_threshold: 18,
            allow_independent_volunteers: false,
            membership_requires_verification: true,
            coordinator_documents_required: false,
            coordinator_email_verification_required: true,
          }
        else if (p === "/api/v1/public/volunteer-terms")
          data = [{ id: ids.term, name: "One year" }]
        else if (
          [
            "/api/v1/organization-types",
            "/api/v1/public/qualifications",
          ].includes(p)
        )
          data = []
        else if (p === "/api/v1/me/notifications/unread-count")
          data = { count: 0 }
        else if (p === "/api/v1/me/notifications/stream")
          return route.fulfill({
            status: 200,
            contentType: "text/event-stream",
            body: ": connected\n\n",
          })
        else {
          unexpected.push(`${m} ${p}`)
          return route.fulfill({
            status: 500,
            json: { detail: "Unexpected fixture endpoint" },
          })
        }
        await route.fulfill({
          status: p === "/api/v1/volunteers/register" ? 201 : 200,
          json: { success: true, message: "OK", data, meta },
        })
      })
      const page = await context.newPage()
      page.setDefaultTimeout(30000)
      page.on("pageerror", (e) => errors.push(e.message))
      if (width === 1440) {
        for (const [legacy, canonical] of [
          ["/join", "/register/volunteer"],
          ["/register", "/register/volunteer"],
          ["/apply/cluster-coordinator", "/register/cluster-coordinator"],
          ["/apply/dzongkhag-coordinator", "/register/dzongkhag-coordinator"],
        ]) {
          const response = await context.request.get(
            `${web}${legacy}?source=registration-check`,
            { maxRedirects: 0 }
          )
          check(
            response.status() === 308 &&
              response.headers().location ===
                `${canonical}?source=registration-check`,
            "Legacy registration URLs redirect permanently to the canonical path and retain query parameters"
          )
        }
      }
      await page.goto(`${web}/register/volunteer`, {
        waitUntil: "domcontentloaded",
        timeout: 90000,
      })
      for (const option of [
        {
          label: "Cluster coordinator",
          route: "/register/cluster-coordinator",
          title: "Cluster coordinator application",
          key: "cluster",
        },
        {
          label: "Dzongkhag coordinator",
          route: "/register/dzongkhag-coordinator",
          title: "Dzongkhag coordinator application",
          key: "dzongkhag",
        },
        {
          label: "Volunteer registration",
          route: "/register/volunteer",
          title: "Volunteer registration",
          key: "volunteer",
        },
      ]) {
        const options = page.getByRole("tablist", {
          name: "Registration options",
          exact: true,
        })
        const originalTabs = await options.elementHandle()
        if (option.key === "cluster") {
          loadingGate = new Promise((resolve) => {
            releaseLoading = resolve
          })
          holdNextRefresh = true
        }
        await options
          .getByRole("tab", { name: option.label, exact: true })
          .click()
        if (option.key === "cluster") {
          try {
            await page
              .getByRole("status", {
                name: "Loading registration form",
                exact: true,
              })
              .first()
              .waitFor()
            check(
              await options.isVisible(),
              "Shadcn tabs remain visible while the next form loads"
            )
            await options
              .locator(
                `[role="tab"][aria-label="${option.label}"][aria-selected="true"]`
              )
              .waitFor()
            check(
              (await page
                .getByRole("tab", { name: option.label, exact: true })
                .getAttribute("aria-selected")) === "true",
              "The selected tab updates immediately while loading"
            )
            if (width === 320)
              await page.screenshot({
                path: path.join(output, "registration-loading-320.png"),
                fullPage: true,
                animations: "disabled",
              })
          } finally {
            releaseLoading()
          }
        }
        await page.waitForURL(`**${option.route}`)
        await page
          .getByRole("heading", { name: option.title, level: 1, exact: true })
          .waitFor()
        await page.getByLabel("First name", { exact: false }).waitFor()
        check(
          await originalTabs.evaluate(
            (node) =>
              node ===
              document.querySelector(
                '[role="tablist"][aria-label="Registration options"]'
              )
          ),
          "The shared tab bar stays mounted across registration route changes"
        )
        check(
          (await options
            .getByRole("tab", { name: option.label, exact: true })
            .getAttribute("aria-selected")) === "true",
          "Registration choices work directly in both directions and identify the current page"
        )
        check(
          (await page
            .locator("#registration-title, #coordinator-application-title")
            .count()) === 0,
          "Registration pages omit the large hero banners"
        )
        check(
          (await page.locator("main [data-slot='card']").count()) === 0,
          "Registration forms have no outer bordered card"
        )
        check(
          await page.evaluate(
            () => document.documentElement.scrollWidth <= innerWidth + 1
          ),
          "Registration choices and forms fit the viewport"
        )
        if (width === 1440 || width === 320)
          await page.screenshot({
            path: path.join(output, `public-${option.key}-${width}.png`),
            fullPage: true,
            animations: "disabled",
          })
      }
      const volunteerTab = page.getByRole("tab", {
        name: "Volunteer registration",
        exact: true,
      })
      await volunteerTab.focus()
      await page.keyboard.press("ArrowRight")
      check(
        (await page
          .getByRole("tab", { name: "Cluster coordinator", exact: true })
          .evaluate((node) => node === document.activeElement)) &&
          page.url().endsWith("/register/volunteer"),
        "Arrow keys move tab focus without navigating until activation"
      )
      await page.keyboard.press("Enter")
      await page.waitForURL("**/register/cluster-coordinator")
      await page.getByLabel("First name", { exact: false }).waitFor()
      check(
        (await page
          .getByRole("tab", { name: "Cluster coordinator", exact: true })
          .getAttribute("aria-selected")) === "true",
        "Enter activates a focused registration tab"
      )
      await page.goBack()
      await page.waitForURL("**/register/volunteer")
      check(
        (await volunteerTab.getAttribute("aria-selected")) === "true",
        "Browser Back restores the selected tab from the URL"
      )
      await page.goForward()
      await page.waitForURL("**/register/cluster-coordinator")
      check(
        (await page
          .getByRole("tab", { name: "Cluster coordinator", exact: true })
          .getAttribute("aria-selected")) === "true",
        "Browser Forward restores the matching registration tab"
      )
      await volunteerTab.click()
      await page.waitForURL("**/register/volunteer")
      await page.getByLabel("First name", { exact: false }).fill("Test")
      check(
        (await page.getByRole("tab").count()) === 3,
        "Standard shadcn tabs select the three registration paths"
      )
      check(
        (await page.getByLabel("Date of birth", { exact: false }).count()) ===
          0,
        "Signup contains account details only"
      )
      await page
        .getByLabel("Email address", { exact: false })
        .fill(identity.email)
      await page.locator("#password").fill("fixture-password-123")
      await page.locator("#confirmPassword").fill("fixture-password-123")
      const registrationInputBounds = await page
        .getByLabel("Email address", { exact: false })
        .boundingBox()
      await page
        .getByRole("button", { name: "Create account", exact: true })
        .click()
      const codeInput = page.getByLabel("Verification code", { exact: true })
      await codeInput.fill("001234")
      check(
        (await codeInput.getAttribute("data-slot")) === "input" &&
          (await codeInput.getAttribute("type")) === "text",
        "Email verification uses one standard shadcn text input"
      )
      const codeBounds = await codeInput.boundingBox()
      const verifyBounds = await page
        .getByRole("button", { name: "Verify email", exact: true })
        .boundingBox()
      check(
        registrationInputBounds &&
          codeBounds &&
          verifyBounds &&
          Math.abs(codeBounds.x - registrationInputBounds.x) < 1 &&
          Math.abs(codeBounds.width - registrationInputBounds.width) < 1 &&
          Math.abs(verifyBounds.x - codeBounds.x) < 1 &&
          Math.abs(verifyBounds.width - codeBounds.width) < 1,
        "Verification input and button match the registration field width and alignment"
      )
      check(
        (await page
          .getByRole("heading", { name: "Verify your email", exact: true })
          .count()) === 1,
        "Email verification has one heading"
      )
      check(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= window.innerWidth
        ),
        "OTP layout stays within the viewport"
      )
      await page.screenshot({
        path: path.join(output, `email-verification-${width}.png`),
        fullPage: true,
        animations: "disabled",
      })
      check(otp === 1, "OTP sent automatically once")
      await page.reload({ waitUntil: "domcontentloaded" })
      await codeInput.waitFor()
      check(
        (await codeInput.inputValue()) === "",
        "Refreshing restores verification without persisting the entered code"
      )
      check(
        await page.getByText(identity.email, { exact: true }).isVisible(),
        "Refreshing restores the pending account email"
      )
      check(
        otp === 1 && created === 1,
        "Refreshing does not send another OTP or recreate the account"
      )
      check(
        await page
          .getByRole("button", { name: /Resend code in \d+s/ })
          .isDisabled(),
        "Refreshing retains the server resend cooldown"
      )
      await codeInput.fill("001234")
      check(
        page.url().endsWith("/register/volunteer"),
        "No dashboard before verification"
      )
      await page
        .getByRole("button", { name: "Verify email", exact: true })
        .click()
      await page.waitForURL("**/dashboard")
      await page.getByText("Your account is ready", { exact: true }).waitFor()
      check(
        (await page
          .getByRole("heading", {
            name: "My coordinator applications",
            exact: true,
          })
          .count()) === 0,
        "Personal applications card is absent from dashboard home"
      )
      await page
        .getByRole("button", { name: "Open account menu", exact: true })
        .click()
      const applications = page.getByRole("menuitem", {
        name: "My coordinator applications",
        exact: true,
      })
      check(
        (await applications.getAttribute("href")) ===
          "/dashboard/my-coordinator-applications",
        "Avatar menu exposes the personal applications destination"
      )
      if (width === 320)
        await page.screenshot({
          path: path.join(output, "account-menu-320.png"),
          fullPage: true,
          animations: "disabled",
        })
      await applications.click()
      await page.waitForURL("**/dashboard/my-coordinator-applications")
      await page
        .getByRole("heading", {
          name: "My coordinator applications",
          exact: true,
        })
        .waitFor()
      await page
        .getByRole("heading", {
          name: "No coordinator applications yet",
          exact: true,
        })
        .waitFor()
      check(
        await page
          .getByRole("heading", {
            name: "No coordinator applications yet",
            exact: true,
          })
          .isVisible(),
        "Account menu opens own applications without management permissions"
      )
      await page.goto(`${web}/dashboard`, {
        waitUntil: "domcontentloaded",
        timeout: 90000,
      })
      await page.getByText("Your account is ready", { exact: true }).waitFor()
      check(
        patches.length === 0,
        "Account creation requires no participation writes"
      )
      check(
        (await page
          .getByRole("link", { name: "Explore events", exact: true })
          .count()) === 1,
        "Event discovery remains available"
      )
      if (width === 320)
        await page.screenshot({
          path: path.join(output, "welcome-dashboard-320.png"),
          fullPage: true,
        })
      await page
        .getByRole("link", {
          name: "Complete participation details",
          exact: true,
        })
        .click()
      await page.locator("#dateOfBirth").waitFor()
      const registrationChoices = page.getByRole("tablist", {
        name: "Registration options",
        exact: true,
      })
      check(
        await registrationChoices
          .getByRole("tab", { name: "Cluster coordinator", exact: true })
          .isEnabled(),
        "Dashboard participation setup includes the coordinator tabs"
      )
      const setupGeometry = await page
        .locator("main:not([data-slot='sidebar-inset'])")
        .evaluate((main) => {
          const box = (element) => {
            const r = element.getBoundingClientRect()
            return { left: r.left, right: r.right, width: r.width }
          }
          return {
            main: box(main),
            heading: box(main.querySelector("h1")),
            progress: box(
              main.querySelector(
                'nav[aria-label="Participation setup progress"]'
              )
            ),
            form: box(main.querySelector("form")),
            action: box(main.querySelector('button[type="submit"]')),
            overflow: document.documentElement.scrollWidth > innerWidth + 1,
          }
        })
      check(
        setupGeometry.main.width <= 900.5,
        "Participation uses the catalog editor's 900px page width"
      )
      check(
        Math.abs(setupGeometry.heading.left - setupGeometry.progress.left) <
          1 &&
          Math.abs(setupGeometry.form.left - setupGeometry.progress.left) < 1 &&
          Math.abs(setupGeometry.form.width - setupGeometry.progress.width) < 1,
        "Participation heading, progress and fields share one aligned content width"
      )
      check(
        Math.abs(setupGeometry.action.right - setupGeometry.form.right) < 1 &&
          !setupGeometry.overflow,
        "Form actions align to the right without horizontal overflow"
      )
      await page.screenshot({
        path: path.join(output, `participation-layout-${width}.png`),
        fullPage: true,
        animations: "disabled",
      })
      await page.locator("#dateOfBirth").fill("2005-10-30")
      await page.getByRole("combobox", { name: /Gender/ }).click()
      await page.getByRole("option", { name: "Other", exact: true }).click()
      await page.locator("#phone").fill("17123456")
      await page
        .getByRole("button", { name: "Save and continue", exact: true })
        .click()
      await page.getByRole("combobox", { name: /Country/ }).waitFor()
      check(
        profile.date_of_birth === "2005-10-30",
        "Personal step saved in server fixture"
      )
      await page.reload({ waitUntil: "domcontentloaded", timeout: 90000 })
      await page.getByRole("combobox", { name: /Country/ }).click()
      check(
        (await page.locator("#dateOfBirth").count()) === 0,
        "Setup resumes after the saved personal step"
      )
      await page.getByRole("option", { name: "Bhutan", exact: true }).click()
      await page.getByRole("combobox", { name: /Dzongkhag/ }).click()
      await page.getByRole("option", { name: "Thimphu", exact: true }).click()
      await page
        .getByRole("radio", { name: "Approved School", exact: true })
        .click()
      await page
        .getByRole("button", { name: "Save and continue", exact: true })
        .click()
      await page.getByText("Read the", { exact: false }).waitFor()
      check(
        membership?.status === "PENDING",
        "Affiliation saved pending approval"
      )
      await page.goto(`${web}/dashboard`, {
        waitUntil: "domcontentloaded",
        timeout: 90000,
      })
      await page
        .getByText("Awaiting organization approval", { exact: true })
        .waitFor()
      check(
        (await page
          .getByRole("link", {
            name: "Complete participation details",
            exact: true,
          })
          .count()) === 0,
        "Pending review is not presented as missing work"
      )
      check(created === 1, "Dashboard setup never re-registers the user")
      const geometry = await page.evaluate(() => ({
        overflow: document.documentElement.scrollWidth > innerWidth + 1,
        storage: localStorage.length + sessionStorage.length,
      }))
      check(!geometry.overflow, "No mobile horizontal overflow")
      check(
        geometry.storage === 0,
        "No tokens or OTP stored in browser storage"
      )
      check(unexpected.length === 0, `Unexpected endpoints: ${unexpected}`)
      check(errors.length === 0, `Browser errors: ${errors}`)
      await context.close()
    }
  } finally {
    await browser.close()
  }
  console.log(
    `${checks} signup/dashboard/resume browser checks passed at 1440, 768 and 320px.`
  )
}
main().catch((e) => {
  console.error(e)
  process.exitCode = 1
})
