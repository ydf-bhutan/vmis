// Local browser fixtures exercise the account UI without modifying real accounts.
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
const timestamp = "2026-10-08T06:00:00Z"
const country = {
  id: uid(2),
  name: "Bhutan",
  iso2: "BT",
  iso3: "BTN",
  structured_locations_enabled: true,
  is_active: true,
}
const india = {
  ...country,
  id: uid(3),
  name: "India",
  iso2: "IN",
  iso3: "IND",
  structured_locations_enabled: false,
}
const type = {
  id: uid(4),
  code: "DZONGKHAG",
  name: "Dzongkhag",
  is_active: true,
  is_required: true,
}
const area = {
  id: uid(5),
  country_id: country.id,
  location_type_id: type.id,
  name: "Paro",
  parent_id: null,
  code: "PARO",
  is_active: true,
}
const profile = {
  first_name: "Tshering",
  middle_name: "Pema",
  last_name: "Yangden",
  date_of_birth: "2004-11-07",
  gender: "FEMALE",
  phone: "+97517882330",
  marital_status: "Single",
  qualification_id: uid(6),
  qualification: "Undergraduate",
  country_id: country.id,
  location_id: area.id,
  address_text: "Shari, Paro",
}
const account = {
  id: uid(1),
  email: "yangden@example.test",
  username: "tyangden",
  status: "ACTIVE",
  full_name: "Tshering Pema Yangden",
  first_name: "Tshering",
  middle_name: "Pema",
  last_name: "Yangden",
  permissions: ["profile.read", "profile.update"],
}
const detail = {
  account,
  profile,
  roles: [{ id: uid(7), code: "VOLUNTEER", name: "Volunteer" }],
  volunteer_profile: {
    volunteer_term_id: uid(8),
    volunteer_term: "One year",
    skills: ["Communication"],
    interests: ["Education"],
    education_details: null,
    motivation: null,
  },
  country,
  location_path: [
    {
      id: area.id,
      name: area.name,
      type_code: type.code,
      type_name: type.name,
    },
  ],
  membership: {
    organization_id: uid(9),
    organization_name: "Example Higher Secondary School",
    status: "PENDING",
  },
  email_verified_at: timestamp,
  last_login_at: timestamp,
  password_changed_at: null,
  created_at: timestamp,
}

async function main() {
  const browser = await chromium.launch({
    executablePath:
      process.env.CHROME_PATH ||
      "C:/Program Files/Google/Chrome/Application/chrome.exe",
    headless: true,
  })
  const output = path.resolve(__dirname, "../../server/tmp/account-browser")
  fs.mkdirSync(output, { recursive: true })
  const errors = [],
    results = []
  async function session(width = 1440, options = {}) {
    const context = await browser.newContext({
      viewport: { width, height: 1000 },
    })
    context.setDefaultTimeout(15000)
    const state = {
      data: structuredClone(detail),
      failRead: false,
      failSave: false,
      passwordError: false,
      signedOut: false,
      ...options,
    }
    const calls = []
    if (state.noProfile) {
      state.data.profile = null
      state.data.volunteer_profile = null
      state.data.country = null
      state.data.location_path = []
      state.data.membership = null
    }
    if (state.readOnly) state.data.account.permissions = ["profile.read"]
    if (state.admin) {
      state.data.roles = [{ id: uid(10), code: "ADMIN", name: "Administrator" }]
      state.data.volunteer_profile = null
    }
    const page = await context.newPage()
    page.on("pageerror", (error) => errors.push(error.message))
    await context.route("**/api/v1/**", async (route) => {
      const req = route.request(),
        url = new URL(req.url()),
        p = url.pathname,
        method = req.method()
      const body = req.postDataJSON()
      calls.push({ p, method, body })
      const respond = (data, status = 200, list = false) =>
        route.fulfill({
          status,
          contentType: "application/json",
          body: JSON.stringify(
            status === 200
              ? {
                  success: true,
                  message: "Fixture",
                  data,
                  ...(list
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
              : { detail: data }
          ),
        })
      if (method === "OPTIONS") return respond(null)
      if (p.endsWith("/auth/refresh"))
        return state.signedOut
          ? respond("Signed out", 401)
          : respond({
              access_token: "account-fixture-token",
              token_type: "bearer",
              expires_in: 900,
            })
      if (p.endsWith("/auth/me"))
        return state.signedOut
          ? respond("Signed out", 401)
          : respond(state.data.account)
      if (p.endsWith("/auth/logout")) {
        state.signedOut = true
        return respond(null)
      }
      if (p.endsWith("/me/account"))
        return state.failRead
          ? respond("Account unavailable", 503)
          : respond(state.data)
      if (p.endsWith("/me/profile") && method === "PATCH") {
        if (state.failSave)
          return respond("Profile service is unavailable. Try again.", 503)
        state.data.profile = { ...(state.data.profile ?? profile), ...body }
        const value = state.data.profile
        Object.assign(state.data.account, {
          first_name: value.first_name,
          middle_name: value.middle_name,
          last_name: value.last_name,
          full_name: [value.first_name, value.middle_name, value.last_name]
            .filter(Boolean)
            .join(" "),
        })
        if (value.country_id !== country.id) {
          state.data.country = india
          state.data.location_path = []
        }
        return respond(value)
      }
      if (p.endsWith("/me/volunteer-profile") && method === "PATCH") {
        state.data.volunteer_profile.volunteer_term_id = body.volunteer_term_id
        state.data.volunteer_profile.volunteer_term =
          body.volunteer_term_id === uid(11) ? "Two years" : null
        return respond(state.data.volunteer_profile)
      }
      if (p.endsWith("/auth/change-password")) {
        if (state.passwordError)
          return respond("Current password is incorrect.", 400)
        state.signedOut = true
        return respond(null)
      }
      if (p.endsWith("/roles")) return respond([], 200, true)
      if (p.endsWith("/onboarding/options"))
        return respond({ membership_requires_verification: true })
      if (p.endsWith("/organization-types")) return respond([])
      if (p.endsWith("/public/qualifications"))
        return respond([{ id: uid(6), name: "Undergraduate" }], 200, true)
      if (p.endsWith("/public/volunteer-terms"))
        return respond(
          [
            { id: uid(8), name: "One year" },
            { id: uid(11), name: "Two years" },
          ],
          200,
          true
        )
      if (p.endsWith("/locations/countries"))
        return respond([country, india], 200, true)
      if (p.endsWith("/locations/areas") || p.endsWith("/locations/roots"))
        return respond([area], 200, true)
      if (p.endsWith("/children")) return respond([], 200, true)
      if (p.endsWith("/hierarchy"))
        return respond({
          country,
          types: [type],
          rules: [],
          root_types: [type],
        })
      if (p.endsWith("/path")) return respond({ country, locations: [area] })
      if (p.endsWith("/types")) return respond([type])
      return respond(`Unhandled fixture ${p}`, 500)
    })
    return { page, context, state, calls }
  }
  async function go(s, suffix = "") {
    await s.page.goto(
      `${process.env.ACCOUNT_TEST_WEB || "http://localhost:3000"}/dashboard/settings${suffix}`,
      { waitUntil: "domcontentloaded", timeout: 60000 }
    )
    await s.page
      .getByRole("heading", { name: "Account Settings", exact: true })
      .waitFor()
    await s.page
      .getByRole("button", {
        name: suffix ? "Change password" : "Edit profile",
        exact: true,
      })
      .waitFor()
  }
  async function noOverflow(s) {
    assert(
      await s.page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth
      ),
      "Account page overflows"
    )
  }
  try {
    for (const width of [360, 768, 1440]) {
      const s = await session(width)
      await go(s)
      await s.page
        .getByRole("heading", { name: account.full_name, exact: true })
        .waitFor()
      assert.equal(
        await s.page
          .getByRole("heading", {
            name: /^(Personal|Contact|Volunteer|Location) information$/,
          })
          .count(),
        4
      )
      await s.page.getByText("Pending verification", { exact: true }).waitFor()
      await noOverflow(s)
      await s.page.screenshot({
        path: path.join(output, `profile-${width}.png`),
        fullPage: true,
      })
      await s.page.getByRole("tab", { name: "Security", exact: true }).focus()
      await s.page
        .getByRole("tab", { name: "Security", exact: true })
        .press("Enter")
      await s.page
        .getByRole("button", { name: "Change password", exact: true })
        .waitFor()
      assert(s.page.url().endsWith("/security"))
      await noOverflow(s)
      await s.page.screenshot({
        path: path.join(output, `security-${width}.png`),
        fullPage: true,
      })
      await s.page.getByRole("tab", { name: "Profile", exact: true }).click()
      await s.page
        .getByRole("button", { name: "Edit profile", exact: true })
        .click()
      const editor = s.page.getByRole("region", {
        name: "Edit profile",
        exact: true,
      })
      await editor
        .getByRole("combobox", { name: "Country", exact: true })
        .waitFor()
      await noOverflow(s)
      await s.page.screenshot({
        path: path.join(output, `edit-profile-${width}.png`),
        fullPage: true,
      })
      await editor.getByRole("button", { name: "Cancel", exact: true }).click()
      await s.context.close()
      results.push(
        `Profile, Security, full-page editor, keyboard tabs and overflow at ${width}px`
      )
    }
    const s = await session()
    await go(s)
    const menu = s.page
      .locator('[data-slot="sidebar-footer"]')
      .getByRole("button")
    await menu.click()
    await s.page
      .getByRole("menuitem", { name: "Account settings", exact: true })
      .waitFor()
    await s.page.keyboard.press("Escape")
    assert(
      await menu
        .textContent()
        .then((value) => value.includes(account.full_name))
    )
    await s.page
      .getByRole("button", { name: "Edit profile", exact: true })
      .click()
    let editor = s.page.getByRole("region", {
      name: "Edit profile",
      exact: true,
    })
    await editor
      .getByRole("textbox", { name: "First name *", exact: true })
      .fill("Updated")
    await editor.getByRole("button", { name: "Cancel", exact: true }).click()
    await s.page
      .getByRole("alertdialog")
      .getByRole("button", { name: "Keep editing" })
      .click()
    assert.equal(
      await editor
        .getByRole("textbox", { name: "First name *", exact: true })
        .inputValue(),
      "Updated"
    )
    s.state.failSave = true
    await editor.getByRole("button", { name: "Save changes" }).click()
    await editor.getByRole("alert").waitFor()
    assert.equal(
      await editor
        .getByRole("textbox", { name: "First name *", exact: true })
        .inputValue(),
      "Updated"
    )
    s.state.failSave = false
    await editor.getByRole("button", { name: "Save changes" }).click()
    await editor.waitFor({ state: "hidden" })
    await s.page
      .getByRole("heading", { name: "Updated Pema Yangden", exact: true })
      .waitFor()
    assert((await menu.textContent()).includes("Updated Pema Yangden"))
    assert.deepEqual(
      s.calls
        .filter(
          (call) => call.method === "PATCH" && call.p.endsWith("/me/profile")
        )
        .at(-1).body,
      { first_name: "Updated" }
    )
    results.push(
      "Profile save failure retains values, dirty close confirmation, partial PATCH and full-name refresh"
    )
    await s.page
      .getByRole("button", { name: "Edit profile", exact: true })
      .click()
    editor = s.page.getByRole("region", { name: "Edit profile", exact: true })
    assert.equal(
      await editor
        .getByLabel("Last name", { exact: true })
        .getAttribute("required"),
      null
    )
    assert.equal(
      await editor
        .getByLabel("Middle name", { exact: true })
        .getAttribute("required"),
      null
    )
    await editor.getByLabel("Last name", { exact: true }).fill("")
    await editor.getByLabel("Middle name", { exact: true }).fill("")
    await editor.getByRole("button", { name: "Save changes" }).click()
    await editor.waitFor({ state: "hidden" })
    await s.page
      .getByRole("heading", { name: "Updated", exact: true })
      .waitFor()
    assert.deepEqual(
      s.calls
        .filter(
          (call) => call.method === "PATCH" && call.p.endsWith("/me/profile")
        )
        .at(-1).body,
      { middle_name: null, last_name: null }
    )
    results.push(
      "Optional middle/last names can be cleared; single-name identity refreshes"
    )
    await s.page
      .getByRole("button", { name: "Edit profile", exact: true })
      .click()
    editor = s.page.getByRole("region", { name: "Edit profile", exact: true })
    await editor.getByRole("combobox", { name: "Country", exact: true }).click()
    await s.page.getByRole("option", { name: "India", exact: true }).click()
    assert.equal(
      await editor
        .getByRole("combobox", { name: "Dzongkhag", exact: true })
        .count(),
      0
    )
    await editor.getByRole("button", { name: "Save changes" }).click()
    await editor.waitFor({ state: "hidden" })
    const saved = s.calls
      .filter(
        (call) => call.method === "PATCH" && call.p.endsWith("/me/profile")
      )
      .at(-1).body
    assert.equal(saved.country_id, india.id)
    assert.equal(saved.location_id, null)
    results.push(
      "Changing country clears the old location and hides Bhutan fields"
    )
    await s.page
      .getByRole("button", { name: "Edit volunteer preferences", exact: true })
      .click()
    const term = s.page.getByRole("region", {
      name: "Volunteer preferences",
      exact: true,
    })
    await term
      .getByRole("combobox", { name: "Volunteer term", exact: true })
      .click()
    await s.page.getByRole("option", { name: "Two years", exact: true }).click()
    await term.getByRole("button", { name: "Save changes" }).click()
    await term.waitFor({ state: "hidden" })
    await s.page.getByText("Two years", { exact: true }).waitFor()
    results.push("Managed volunteer term selector saves a catalog ID")
    await s.page.getByRole("tab", { name: "Security", exact: true }).click()
    await s.page
      .getByLabel("Current password", { exact: true })
      .fill("existing-fixture-password")
    await s.page
      .getByLabel("New password", { exact: true })
      .fill("changed-fixture-password")
    await s.page
      .getByLabel("Confirm new password", { exact: true })
      .fill("different-fixture-password")
    await s.page
      .getByRole("button", { name: "Change password", exact: true })
      .click()
    await s.page.getByText("Passwords do not match.", { exact: true }).waitFor()
    assert.equal(
      s.calls.filter((call) => call.p.endsWith("/auth/change-password")).length,
      0
    )
    await s.page
      .getByLabel("Confirm new password", { exact: true })
      .fill("changed-fixture-password")
    s.state.passwordError = true
    await s.page
      .getByRole("button", { name: "Change password", exact: true })
      .click()
    await s.page
      .getByRole("alert")
      .getByText("Current password is incorrect.", { exact: true })
      .waitFor()
    assert.equal(
      s.calls.filter((call) => call.p.endsWith("/auth/change-password")).length,
      1
    )
    const newField = s.page.getByLabel("New password", { exact: true })
    await s.page
      .getByRole("button", { name: "Show new password", exact: true })
      .click()
    assert.equal(await newField.getAttribute("type"), "text")
    await s.page
      .getByRole("button", { name: "Hide new password", exact: true })
      .click()
    s.state.passwordError = false
    await s.page
      .getByRole("button", { name: "Change password", exact: true })
      .click()
    await s.page.waitForURL("**/login")
    results.push(
      "Password confirmation, error recovery without refresh retry, reveal control and sign-out"
    )
    await s.context.close()
    for (const options of [
      { readOnly: true },
      { noProfile: true },
      { admin: true },
      { failRead: true },
    ]) {
      const s = await session(360, options)
      if (options.failRead) {
        await s.page.goto(
          `${process.env.ACCOUNT_TEST_WEB || "http://localhost:3000"}/dashboard/settings`
        )
        await s.page
          .getByRole("heading", { name: "Your profile could not be loaded" })
          .waitFor()
        s.state.failRead = false
        await s.page
          .getByRole("button", { name: "Try again", exact: true })
          .click()
        await s.page
          .getByRole("button", { name: "Edit profile", exact: true })
          .waitFor()
      } else {
        await go(s)
        if (options.readOnly)
          assert(
            await s.page
              .getByRole("button", { name: "Edit profile", exact: true })
              .isDisabled()
          )
        if (options.admin)
          assert.equal(
            await s.page
              .getByRole("heading", {
                name: "Volunteer information",
                exact: true,
              })
              .count(),
            0
          )
        if (options.noProfile) {
          await s.page
            .getByRole("button", { name: "Edit profile", exact: true })
            .click()
          const editor = s.page.getByRole("region", {
            name: "Edit profile",
            exact: true,
          })
          assert.equal(
            await editor
              .getByRole("textbox", { name: "First name *", exact: true })
              .inputValue(),
            "Tshering"
          )
          await editor
            .getByRole("button", { name: "Save changes", exact: true })
            .click()
          await editor.waitFor({ state: "hidden" })
        }
      }
      await noOverflow(s)
      await s.context.close()
      results.push(`Account edge case: ${JSON.stringify(options)}`)
    }
    assert.deepEqual(errors, [])
    fs.writeFileSync(
      path.join(output, "results.json"),
      JSON.stringify(
        { results, errors, api: "Controlled fixtures; no real account edits" },
        null,
        2
      )
    )
    console.log(
      `Account UI: ${results.length} scenarios passed; no page errors. API responses were controlled fixtures.`
    )
  } finally {
    await browser.close()
  }
}
main().catch((error) => {
  console.error(error)
  process.exitCode = 1
})
