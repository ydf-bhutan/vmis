const assert = require("node:assert/strict")
const path = require("node:path")
const fs = require("node:fs")
const { chromium } = require(
  path.resolve(
    __dirname,
    "../../server/tmp/registration-browser/node_modules/playwright"
  )
)
const uid = (n) => `00000000-0000-4000-8000-${String(n).padStart(12, "0")}`
const web = process.env.GUEST_TEST_WEB || "http://localhost:3000"
const user = {
  id: uid(1),
  username: "guest-test",
  full_name: "Guest Test",
  email: "guest@example.test",
  status: "ACTIVE",
  permissions: [],
  avatar_file_id: null,
}
const options = {
  consent_policy: "NONE",
  consent_age_threshold: 18,
  allow_independent_volunteers: true,
  membership_requires_verification: false,
  coordinator_documents_required: false,
  coordinator_email_verification_required: true,
}
async function main() {
  const browser = await chromium.launch({
    executablePath: "C:/Program Files/Google/Chrome/Application/chrome.exe",
    headless: true,
  })
  const errors = [],
    results = []
  const output = path.resolve(__dirname, "../../server/tmp/guest-pages-browser")
  fs.mkdirSync(output, { recursive: true })
  async function session(signedIn = false, width = 1440) {
    const context = await browser.newContext({
      viewport: { width, height: 1000 },
    })
    const page = await context.newPage()
    page.on("pageerror", (error) => errors.push(error.message))
    const state = {
      signedIn,
      verified: false,
      failSession: false,
      holdSession: false,
      release: null,
      profile: {},
      calls: [],
    }
    await context.route("**/api/v1/**", async (route) => {
      const request = route.request(),
        p = new URL(request.url()).pathname,
        method = request.method()
      state.calls.push({ p, method })
      const reply = (data, status = 200, paginated = false) =>
        route.fulfill({
          status,
          contentType: "application/json",
          body: JSON.stringify(
            status === 200
              ? {
                  success: true,
                  message: null,
                  data,
                  ...(paginated
                    ? {
                        meta: {
                          page: 1,
                          page_size: 100,
                          total_items: data.length,
                          total_pages: 1,
                          has_next: false,
                        },
                      }
                    : {}),
                }
              : { detail: data }
          ),
        })
      if (p.endsWith("/auth/refresh") || p.endsWith("/auth/me")) {
        if (state.holdSession)
          await new Promise((resolve) => {
            state.release = resolve
          })
        if (state.failSession) return reply("Session service unavailable", 503)
        if (!state.signedIn) return reply("Not authenticated", 401)
        return reply(
          p.endsWith("/auth/refresh")
            ? { access_token: "fixture-access", token_type: "bearer" }
            : user
        )
      }
      if (p.endsWith("/auth/login")) {
        state.signedIn = true
        return reply({ access_token: "fixture-access", token_type: "bearer" })
      }
      if (p.endsWith("/volunteers/register")) return reply({ id: user.id })
      if (p.endsWith("/onboarding/options")) return reply(options)
      if (p.endsWith("/countries"))
        return reply(
          [
            {
              id: uid(2),
              name: "India",
              iso2: "IN",
              iso3: "IND",
              structured_locations_enabled: false,
              is_active: true,
            },
          ],
          200,
          true
        )
      if (p.endsWith("/organization-types")) return reply([])
      if (p.endsWith("/public/qualifications"))
        return reply([{ id: uid(3), name: "Undergraduate" }], 200, true)
      if (p.endsWith("/public/volunteer-terms"))
        return reply([{ id: uid(4), name: "One year" }], 200, true)
      if (p.endsWith("/roles")) return reply([], 200, true)
      if (p.endsWith("/me/onboarding-status"))
        return reply({
          account: { created: true, email_verified: state.verified },
          volunteer: {
            volunteer_role: true,
            consent_status: null,
            organization_membership_status: null,
            eligible_for_participation: true,
            blocking_reasons: [],
          },
        })
      if (p.endsWith("/me/profile")) {
        if (method === "PATCH") state.profile = JSON.parse(request.postData())
        return reply(state.profile)
      }
      if (p.endsWith("/me/volunteer-profile")) return reply({})
      if (p.endsWith("/me/volunteer-consent"))
        return reply("No consent on file", 404)
      if (p.endsWith("/auth/email-verification/request")) {
        state.verified = true
        return reply({
          verification_id: null,
          email_verified: true,
          delivery_status: "ALREADY_VERIFIED",
          expires_at: null,
        })
      }
      errors.push(`Unhandled fixture: ${method} ${p}`)
      return reply("Unexpected fixture", 500)
    })
    return { page, context, state }
  }
  try {
    for (const width of [360, 1440]) {
      for (const route of ["/login", "/register"]) {
        const s = await session(true, width)
        await s.page.goto(web + route, { waitUntil: "domcontentloaded" })
        await s.page.waitForURL("**/dashboard")
        await s.page
          .getByRole("heading", { name: "Dashboard", exact: true })
          .waitFor()
        assert.equal(
          await s.page.locator("input#email, input#firstName").count(),
          0
        )
        results.push(`${route}: signed-in visitor redirected, ${width}px`)
        await s.context.close()
        const guest = await session(false, width)
        await guest.page.goto(web + route, { waitUntil: "domcontentloaded" })
        await guest.page
          .locator(route === "/login" ? "input#email" : "input#firstName")
          .waitFor()
        assert.equal(new URL(guest.page.url()).pathname, route)
        assert(
          await guest.page.evaluate(
            () => document.documentElement.scrollWidth <= innerWidth
          )
        )
        await guest.page.screenshot({
          path: path.join(output, `${route.slice(1)}-guest-${width}.png`),
        })
        results.push(`${route}: guest form available, ${width}px`)
        await guest.context.close()
      }
    }
    {
      const s = await session()
      s.state.holdSession = true
      await s.page.goto(web + "/login", { waitUntil: "domcontentloaded" })
      await s.page
        .getByRole("status")
        .getByText(/Checking your session/)
        .waitFor()
      assert.equal(await s.page.locator("input#email").count(), 0)
      while (!s.state.release)
        await new Promise((resolve) => setTimeout(resolve, 10))
      s.state.holdSession = false
      s.state.release()
      await s.page.locator("input#email").waitFor()
      await s.page.locator("input#email").fill(user.email)
      await s.page.locator("input#password").fill("fixture-password-123")
      await s.page.getByRole("button", { name: "Login", exact: true }).click()
      await s.page.waitForURL("**/dashboard")
      results.push(
        "Session check hides form; normal login still opens dashboard"
      )
      await s.context.close()
    }
    {
      const s = await session()
      s.state.failSession = true
      await s.page.goto(web + "/register", { waitUntil: "domcontentloaded" })
      await s.page
        .getByRole("heading", {
          name: "We couldn't verify your session",
          exact: true,
        })
        .waitFor()
      assert.equal(await s.page.locator("input#firstName").count(), 0)
      s.state.failSession = false
      await s.page
        .getByRole("button", { name: "Try again", exact: true })
        .click()
      await s.page.locator("input#firstName").waitFor()
      results.push("Session outage hides registration; retry recovers")
      await s.context.close()
    }
    {
      const s = await session()
      await s.page.goto(web + "/register", { waitUntil: "domcontentloaded" })
      const select = async (id, text) => {
        await s.page.locator("#" + id).click()
        await s.page.getByRole("option", { name: text, exact: true }).click()
      }
      const next = async (name = "Continue") =>
        s.page.getByRole("button", { name, exact: true }).last().click()
      await s.page.locator("#firstName").fill("Guest")
      await select("gender", "Other")
      await s.page.locator("#dateOfBirth").fill("2004-01-01")
      await s.page.locator("#phone").fill("17234567")
      await next()
      await s.page
        .getByRole("button", {
          name: "Register without an organization",
          exact: true,
        })
        .click()
      await select("country", "India")
      await next()
      await select("volunteerTerm", "One year")
      await next()
      await s.page.locator("#username").fill(user.username)
      await s.page.locator("#email").fill(user.email)
      await s.page.locator("#password").fill("fixture-password-123")
      await s.page.locator("#confirmPassword").fill("fixture-password-123")
      await next("Review registration")
      await next("Create account and submit")
      await s.page
        .getByText("Confirm your email address", { exact: true })
        .waitFor()
      assert.equal(new URL(s.page.url()).pathname, "/register")
      assert(s.state.signedIn)
      await next("Send verification email")
      await next("Finish registration")
      await s.page
        .getByRole("heading", {
          name: "Volunteer registration submitted",
          exact: true,
        })
        .waitFor()
      assert.equal(new URL(s.page.url()).pathname, "/register")
      assert.equal(s.state.profile.first_name, "Guest")
      await s.page.reload({ waitUntil: "domcontentloaded" })
      await s.page.waitForURL("**/dashboard")
      results.push(
        "Registration continues through sign-in and verification; reopening redirects"
      )
      await s.context.close()
    }
    {
      const s = await session(true)
      await s.page.goto(web + "/apply/cluster-coordinator", {
        waitUntil: "domcontentloaded",
      })
      await s.page
        .getByRole("tab", { name: "I have an account", exact: true })
        .waitFor()
      assert.equal(new URL(s.page.url()).pathname, "/apply/cluster-coordinator")
      results.push(
        "Existing account holders can still access coordinator applications"
      )
      await s.context.close()
    }
    assert.deepEqual(errors, [])
    fs.writeFileSync(
      path.join(output, "results.json"),
      JSON.stringify(
        {
          results,
          errors,
          api: "Controlled fixtures; no real database changes",
        },
        null,
        2
      )
    )
    console.log(
      `Guest pages: ${results.length} browser scenarios passed; no page errors.`
    )
  } finally {
    await browser.close()
  }
}
main().catch((error) => {
  console.error(error)
  process.exitCode = 1
})
