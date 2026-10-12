// Controlled API/storage fixtures. Never updates real accounts or uploads to RustFS.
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
const image = fs.readFileSync(
  path.resolve(__dirname, "../../server/tmp/avatar-browser/photo.png")
)
const output = path.resolve(__dirname, "../../server/tmp/avatar-browser")
const base = process.env.ACCOUNT_TEST_WEB || "http://localhost:3000"

async function main() {
  const browser = await chromium.launch({
    executablePath: "C:/Program Files/Google/Chrome/Application/chrome.exe",
    headless: true,
  })
  const results = [],
    errors = []
  async function session(width, options = {}) {
    const context = await browser.newContext({
      viewport: { width, height: 1000 },
    })
    context.setDefaultTimeout(15000)
    const account = {
      id: uid(1),
      email: "yangden@example.test",
      username: "tyangden",
      status: "ACTIVE",
      full_name: "Tshering Pema Yangden",
      first_name: "Tshering",
      middle_name: "Pema",
      last_name: "Yangden",
      avatar_file_id: options.existing ? uid(20) : null,
      permissions: options.readOnly
        ? ["profile.read"]
        : ["profile.read", "profile.update", "files.upload", "files.view_own"],
    }
    const detail = {
      account,
      profile: {
        first_name: "Tshering",
        middle_name: "Pema",
        last_name: "Yangden",
        phone: "+97517882330",
        date_of_birth: "2004-11-07",
        gender: "FEMALE",
        marital_status: "Single",
        qualification: null,
        qualification_id: null,
        country_id: null,
        location_id: null,
        address_text: null,
      },
      roles: [{ id: uid(2), code: "VOLUNTEER", name: "Volunteer" }],
      volunteer_profile: null,
      country: null,
      location_path: [],
      membership: null,
      email_verified_at: "2026-10-08T06:00:00Z",
      created_at: "2026-10-08T06:00:00Z",
      last_login_at: null,
      password_changed_at: null,
    }
    const state = {
      failPut: false,
      failAttach: false,
      failImage: false,
      next: 30,
      ...options,
    }
    const calls = []
    const page = await context.newPage()
    page.on("pageerror", (error) => errors.push(error.message))
    await context.route("https://avatar-storage.test/**", async (route) => {
      const request = route.request()
      calls.push({
        method: request.method(),
        p: new URL(request.url()).pathname,
        headers: request.headers(),
        storage: true,
      })
      if (request.method() === "PUT")
        return route.fulfill({
          status: state.failPut ? 503 : 200,
          body: "",
          headers: { "access-control-allow-origin": "*" },
        })
      return route.fulfill({
        status: state.failImage ? 404 : 200,
        contentType: "image/png",
        body: state.failImage ? "" : image,
      })
    })
    await context.route("**/api/v1/**", async (route) => {
      const request = route.request(),
        p = new URL(request.url()).pathname,
        method = request.method(),
        body = request.postDataJSON()
      calls.push({ p, method, body })
      const respond = (data, status = 200) =>
        route.fulfill({
          status,
          contentType: "application/json",
          body: JSON.stringify(
            status < 400
              ? { success: true, message: "Fixture", data }
              : { detail: data }
          ),
        })
      if (method === "OPTIONS") return respond(null)
      if (p.endsWith("/auth/refresh"))
        return respond({
          access_token: "avatar-fixture-token",
          token_type: "bearer",
          expires_in: 900,
        })
      if (p.endsWith("/auth/me")) return respond(account)
      if (p.endsWith("/me/account")) return respond(detail)
      if (p.endsWith("/me/avatar")) {
        if (method === "PATCH") {
          if (state.failAttach)
            return respond("Profile service unavailable. Try again.", 503)
          assert.equal(body.file_id, state.uploadId)
          account.avatar_file_id = body.file_id
          return respond({ avatar_file_id: body.file_id })
        }
        if (method === "DELETE") {
          account.avatar_file_id = null
          return respond({ avatar_file_id: null })
        }
        return respond(
          account.avatar_file_id
            ? {
                file_id: account.avatar_file_id,
                download_url: `https://avatar-storage.test/display/${account.avatar_file_id}`,
                expires_at: new Date(Date.now() + 900000).toISOString(),
              }
            : null
        )
      }
      if (p.endsWith("/files/uploads") && method === "POST") {
        assert.equal(body.purpose, "USER_AVATAR")
        assert.equal(body.content_type, "image/png")
        assert.equal(body.size_bytes, image.length)
        assert.match(body.checksum_sha256, /^[a-f0-9]{64}$/)
        state.uploadId = uid(state.next++)
        return respond(
          {
            file_id: state.uploadId,
            upload_session_id: uid(90),
            upload_type: "SINGLE",
            upload_url: `https://avatar-storage.test/upload/${state.uploadId}`,
            required_headers: {
              "content-type": "image/png",
              "x-amz-meta-file-id": state.uploadId,
            },
          },
          201
        )
      }
      if (p.endsWith("/complete"))
        return respond({ id: state.uploadId, status: "READY" })
      if (p.includes("/files/") && method === "DELETE") return respond(null)
      if (
        [
          "/roles",
          "/locations/countries",
          "/public/qualifications",
          "/public/volunteer-terms",
        ].some((suffix) => p.endsWith(suffix))
      )
        return route.fulfill({
          contentType: "application/json",
          body: JSON.stringify({
            success: true,
            data: [],
            meta: {
              page: 1,
              page_size: 100,
              total_items: 0,
              total_pages: 0,
              has_next: false,
              has_previous: false,
            },
          }),
        })
      if (p.endsWith("/organization-types")) return respond([])
      if (p.endsWith("/onboarding/options"))
        return respond({ membership_requires_verification: true })
      throw new Error(`Unexpected API ${method} ${p}`)
    })
    return { context, page, state, account, calls }
  }
  const select = (s) =>
    s.page.getByLabel("Choose image", { exact: true }).setInputFiles({
      name: "photo.png",
      mimeType: "image/png",
      buffer: image,
    })
  const count = (s, p, method) =>
    s.calls.filter((c) => c.p.endsWith(p) && c.method === method).length
  const noOverflow = async (s) =>
    assert.equal(
      await s.page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth + 1
      ),
      true
    )
  const open = async (s) => {
    await s.page.goto(`${base}/dashboard/settings`)
    await s.page
      .getByRole("button", { name: "Change photo", exact: true })
      .click()
    try {
      await s.page
        .getByRole("region", { name: "Profile photo", exact: true })
        .waitFor()
    } catch (error) {
      console.log(
        s.page.url(),
        await s.page.locator("main").innerText(),
        errors
      )
      await s.page.screenshot({
        path: path.join(output, "failed.png"),
        fullPage: true,
      })
      throw error
    }
    assert.equal(await s.page.getByRole("dialog").count(), 0)
  }
  try {
    for (const width of [360, 1440]) {
      const s = await session(width)
      await open(s)
      assert(
        await s.page
          .getByRole("button", { name: "Save photo", exact: true })
          .isDisabled()
      )
      await select(s)
      await s.page
        .getByRole("img", { name: "Selected photo preview" })
        .waitFor()
      await noOverflow(s)
      await s.page.screenshot({
        path: path.join(output, `editor-${width}.png`),
        fullPage: true,
      })
      await s.page
        .getByRole("button", { name: "Save photo", exact: true })
        .click()
      await s.page.waitForURL("**/dashboard/settings")
      await s.page
        .getByRole("img", {
          name: "Tshering Pema Yangden's avatar",
          exact: true,
        })
        .first()
        .waitFor()
      assert.equal(count(s, "/files/uploads", "POST"), 1)
      assert.equal(count(s, "/me/avatar", "PATCH"), 1)
      const put = s.calls.find((c) => c.storage && c.method === "PUT")
      assert(!put.headers.authorization && !put.headers.cookie)
      assert.equal(put.headers["x-amz-meta-file-id"], s.account.avatar_file_id)
      await noOverflow(s)
      await s.page.screenshot({
        path: path.join(output, `saved-${width}.png`),
        fullPage: true,
      })
      assert.equal(
        await s.page
          .getByRole("img", {
            name: "Tshering Pema Yangden's avatar",
            exact: true,
          })
          .count(),
        width >= 1024 ? 3 : 2
      )
      await s.page.reload()
      await s.page
        .getByRole("img", {
          name: "Tshering Pema Yangden's avatar",
          exact: true,
        })
        .first()
        .waitFor()
      await s.page
        .getByRole("button", { name: "Change photo", exact: true })
        .click()
      await s.page
        .getByRole("button", { name: "Remove photo", exact: true })
        .click()
      await s.page
        .getByRole("alertdialog")
        .getByRole("button", { name: "Keep editing" })
        .click()
      assert.equal(count(s, "/me/avatar", "DELETE"), 0)
      await s.page
        .getByRole("button", { name: "Remove photo", exact: true })
        .click()
      await s.page
        .getByRole("alertdialog")
        .getByRole("button", { name: "Remove photo", exact: true })
        .click()
      await s.page.waitForURL("**/dashboard/settings")
      await s.page.waitForFunction(
        () =>
          !document.querySelector('img[alt="Tshering Pema Yangden\'s avatar"]')
      )
      assert.equal(count(s, "/me/avatar", "DELETE"), 1)
      results.push(
        `Upload, preview, shared photos, reload and confirmed removal at ${width}px`
      )
      await s.context.close()
    }
    {
      const s = await session(360, { failPut: true })
      await open(s)
      await select(s)
      await s.page
        .getByRole("button", { name: "Save photo", exact: true })
        .click()
      await s.page
        .getByRole("alert")
        .getByText(
          "Your photo could not be uploaded. Check your connection and try again.",
          { exact: true }
        )
        .waitFor()
      assert.equal(count(s, "/complete", "POST"), 0)
      assert.equal(count(s, "/me/avatar", "PATCH"), 0)
      assert.equal(count(s, s.state.uploadId, "DELETE"), 1)
      await s.page
        .getByRole("img", { name: "Selected photo preview" })
        .waitFor()
      s.state.failPut = false
      await s.page
        .getByRole("button", { name: "Save photo", exact: true })
        .click()
      await s.page.waitForURL("**/dashboard/settings")
      results.push(
        "Failed storage upload retains preview, cleans draft and retries"
      )
      await s.context.close()
    }
    {
      const s = await session(1440, { failAttach: true })
      await open(s)
      await select(s)
      await s.page
        .getByRole("button", { name: "Save photo", exact: true })
        .click()
      await s.page
        .getByRole("alert")
        .getByText("Profile service unavailable. Try again.", { exact: true })
        .waitFor()
      s.state.failAttach = false
      await s.page
        .getByRole("button", { name: "Save photo", exact: true })
        .click()
      await s.page.waitForURL("**/dashboard/settings")
      assert.equal(count(s, "/files/uploads", "POST"), 1)
      assert.equal(count(s, "/me/avatar", "PATCH"), 2)
      results.push("Attachment retry reuses verified upload")
      await s.context.close()
    }
    {
      const s = await session(360)
      await open(s)
      for (const invalid of [
        {
          name: "bad.svg",
          mimeType: "image/svg+xml",
          buffer: Buffer.from("<svg/>"),
        },
        { name: "empty.png", mimeType: "image/png", buffer: Buffer.alloc(0) },
        {
          name: "large.png",
          mimeType: "image/png",
          buffer: Buffer.alloc(5 * 1024 * 1024 + 1),
        },
      ]) {
        await s.page
          .getByLabel("Choose image", { exact: true })
          .setInputFiles(invalid)
        await s.page.locator('p[role="alert"]').waitFor()
        assert(
          await s.page
            .getByRole("button", { name: "Save photo", exact: true })
            .isDisabled()
        )
      }
      assert.equal(count(s, "/files/uploads", "POST"), 0)
      await select(s)
      await s.page.getByRole("button", { name: "Cancel", exact: true }).click()
      await s.page
        .getByRole("alertdialog")
        .getByRole("button", { name: "Keep editing" })
        .click()
      await s.page.getByRole("button", { name: "Back", exact: true }).click()
      await s.page
        .getByRole("alertdialog")
        .getByRole("button", { name: "Discard photo" })
        .click()
      await s.page.waitForURL("**/dashboard/settings")
      results.push(
        "Invalid files blocked before upload; discard confirmation preserves selection"
      )
      await s.context.close()
    }
    {
      const s = await session(360, { readOnly: true })
      await s.page.goto(`${base}/dashboard/settings`)
      await s.page
        .getByRole("heading", { name: "Account Settings", exact: true })
        .waitFor()
      assert.equal(
        await s.page
          .getByRole("button", { name: "Change photo", exact: true })
          .count(),
        0
      )
      await s.page.goto(`${base}/dashboard/settings/avatar`)
      await s.page
        .getByRole("heading", { name: "Profile editing unavailable" })
        .waitFor()
      assert.equal(
        await s.page.getByLabel("Choose image", { exact: true }).count(),
        0
      )
      results.push("Permission-aware controls and direct-route guard")
      await s.context.close()
    }
    {
      const s = await session(1440, { existing: true, failImage: true })
      await s.page.goto(`${base}/dashboard/settings`)
      await s.page
        .getByRole("button", { name: "Change photo", exact: true })
        .waitFor()
      await s.page.waitForFunction(
        () =>
          !document.querySelector('img[alt="Tshering Pema Yangden\'s avatar"]')
      )
      await s.page.getByText("TP", { exact: true }).first().waitFor()
      await noOverflow(s)
      results.push("Unavailable saved image falls back to initials")
      await s.context.close()
    }
    assert.deepEqual(errors, [])
    fs.writeFileSync(
      path.join(output, "results.json"),
      JSON.stringify(
        {
          results,
          errors,
          api: "Controlled fixtures; no real uploads/accounts changed",
        },
        null,
        2
      )
    )
    console.log(
      `Avatar UI: ${results.length} scenarios passed; no page errors or horizontal overflow.`
    )
  } finally {
    await browser.close()
  }
}
main().catch((error) => {
  console.error(error)
  process.exitCode = 1
})
