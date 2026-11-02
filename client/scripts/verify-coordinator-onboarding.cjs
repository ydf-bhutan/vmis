// Synthetic browser fixtures only: no real accounts, emails, uploads or applications.
const assert = require("node:assert/strict")
const fs = require("node:fs")
const path = require("node:path")
const { chromium } = require("@playwright/test")
const web = process.env.REGISTRATION_TEST_WEB || "http://127.0.0.1:3000"
const output = path.resolve(__dirname, "../test-results/coordinator-onboarding")
const uid = "10000000-0000-4000-8000-000000000001"
const country = "10000000-0000-4000-8000-000000000002"
const area = "10000000-0000-4000-8000-000000000003"
const org = "10000000-0000-4000-8000-000000000004"
const meta = {
  page: 1,
  page_size: 20,
  total_items: 1,
  total_pages: 1,
  has_next: false,
  has_previous: false,
}
let checks = 0
function check(condition, message) {
  assert(condition, message)
  checks++
}

async function main() {
  fs.mkdirSync(output, { recursive: true })
  const browser = await chromium.launch({ channel: "chrome", headless: true })
  try {
    for (const width of [1440, 768, 320])
      for (const kind of ["cluster", "dzongkhag"]) {
        let verified = false,
          pending = false,
          intent = "volunteer",
          otp = 0,
          created = 0,
          uploads = 0
        let challenge = null,
          draft = null,
          submitted = null
        const unexpected = [],
          errors = []
        const profile = {
          first_name: "Applicant",
          last_name: "Test",
          middle_name: null,
          gender: null,
          date_of_birth: null,
          phone: null,
          country_id: null,
          location_id: null,
          qualification_id: null,
        }
        const identity = {
          id: uid,
          email: "applicant@example.test",
          username: "vmis_generated",
          status: "ACTIVE",
          roles: [],
          permissions: ["profile.read", "profile.update", "activities.read"],
        }
        const context = await browser.newContext({
          viewport: { width, height: 1000 },
          reducedMotion: "reduce",
        })
        await context.route("https://uploads.vmis.test/**", (route) =>
          route.fulfill({
            status: 200,
            body: "",
            headers: {
              "access-control-allow-origin": "*",
              "access-control-allow-methods": "PUT, OPTIONS",
              "access-control-allow-headers": "*",
            },
          })
        )
        await context.route("**/api/v1/**", async (route) => {
          const req = route.request(),
            p = new URL(req.url()).pathname,
            method = req.method()
          const body = () => req.postDataJSON()
          let data
          if (p === "/api/v1/auth/me") {
            if (!verified)
              return route.fulfill({
                status: 401,
                json: { detail: "No session" },
              })
            data = identity
          } else if (p === "/api/v1/auth/refresh") {
            if (!verified)
              return route.fulfill({
                status: 401,
                json: { detail: "No session" },
              })
            data = { access_token: "verified-fixture" }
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
            data = { access_token: "verified-fixture" }
          } else if (p === "/api/v1/auth/register") {
            check(
              !("username" in body()) && !("date_of_birth" in body()),
              "Coordinator signup collects account fields only"
            )
            created++
            data = identity
          } else if (p === "/api/v1/auth/email-verification/session") {
            pending = method !== "DELETE"
            if (pending) intent = body().registration_intent
            data = {
              user_id: uid,
              email: identity.email,
              verification_token: "limited-fixture",
              registration_intent: intent,
            }
          } else if (p === "/api/v1/auth/email-verification/resume") {
            data = pending
              ? {
                  user_id: uid,
                  email: identity.email,
                  verification_token: "limited-fixture",
                  registration_intent: intent,
                  challenge,
                }
              : null
          } else if (p === "/api/v1/auth/email-verification/request") {
            otp++
            challenge = {
              verification_id: "fixture-challenge",
              email_verified: false,
              expires_at: new Date(Date.now() + 600000).toISOString(),
              resend_available_at: new Date(Date.now() + 60000).toISOString(),
            }
            data = challenge
          } else if (p === "/api/v1/auth/email-verification/confirm") {
            check(
              body().code === "001234",
              "Verification preserves leading zeroes"
            )
            verified = true
            pending = false
            data = { email_verified: true }
          } else if (p === "/api/v1/me/account")
            data = {
              account: identity,
              profile,
              roles: [],
              volunteer_profile: null,
              membership: null,
              country: null,
              location_path: [],
              email_verified_at: new Date().toISOString(),
            }
          else if (p === "/api/v1/me/profile" && method === "PATCH") {
            Object.assign(profile, body())
            data = profile
          } else if (
            p.startsWith("/api/v1/me/coordinator-application-drafts/") &&
            method === "DELETE"
          ) {
            check(
              Number(new URL(req.url()).searchParams.get("version")) ===
                draft.version,
              "Discard checks the current draft version"
            )
            draft = null
            data = null
          } else if (
            p === `/api/v1/me/coordinator-application-drafts/${kind}` &&
            method === "POST"
          ) {
            if (!draft)
              draft = {
                id: "10000000-0000-4000-8000-000000000010",
                kind,
                version: 1,
                step: "details",
                data: {},
                request_organization: false,
                organization_request_id: null,
                organization_supporting_file_id: null,
                supporting_file_id: null,
                psea_certificate_file_id: null,
                file_names: {},
                updated_at: new Date().toISOString(),
              }
            data = draft
          } else if (
            p.startsWith("/api/v1/me/coordinator-application-drafts/") &&
            method === "PUT"
          ) {
            check(
              body().version === draft.version,
              "Draft save checks the current version"
            )
            check(
              !["password", "confirmPassword", "email", "username"].some(
                (key) => key in body().data
              ),
              "Draft persistence excludes credentials"
            )
            draft = {
              ...draft,
              ...body(),
              version: draft.version + 1,
              updated_at: new Date().toISOString(),
            }
            if (draft.supporting_file_id)
              draft.file_names.supporting_file_id = "appointment.pdf"
            data = draft
          } else if (p === "/api/v1/me/coordinator-application-drafts")
            data = draft ? [draft] : []
          else if (p === "/api/v1/me/coordinator-applications")
            data = submitted ? [submitted] : []
          else if (
            p === "/api/v1/coordinator-applications" &&
            method === "POST"
          ) {
            check(
              body().draft_id === draft.id &&
                body().draft_version === draft.version,
              "Submit consumes the latest saved draft"
            )
            submitted = {
              ...body(),
              id: "10000000-0000-4000-8000-000000000020",
              applicant_user_id: uid,
              status: "PENDING",
              actions: [],
            }
            draft = null
            data = submitted
          } else if (p === "/api/v1/files/uploads" && method === "POST") {
            uploads++
            data = {
              upload_type: "SINGLE",
              upload_session_id: "fixture-upload",
              upload_url: "https://uploads.vmis.test/document",
              required_headers: {},
            }
          } else if (p === "/api/v1/files/uploads/fixture-upload/complete")
            data = {
              id: "10000000-0000-4000-8000-000000000030",
              status: "READY",
            }
          else if (p === "/api/v1/locations/countries")
            data = [
              {
                id: country,
                name: "Bhutan",
                iso2: "BT",
                structured_locations_enabled: true,
              },
            ]
          else if (p === "/api/v1/locations/areas")
            data = [{ id: area, name: "Thimphu" }]
          else if (p === `/api/v1/locations/${area}/children`) data = []
          else if (p === "/api/v1/organizations")
            data = [
              {
                id: org,
                name: "Approved School",
                country_id: country,
                location_id: area,
                status: "ACTIVE",
              },
            ]
          else if (p === "/api/v1/onboarding/options")
            data = {
              consent_policy: "NONE",
              allow_independent_volunteers: false,
              membership_requires_verification: true,
              coordinator_documents_required: true,
              coordinator_email_verification_required: true,
            }
          else if (p === "/api/v1/me/notifications/unread-count")
            data = { count: 0 }
          else if (p === "/api/v1/me/notifications/stream")
            return route.fulfill({
              contentType: "text/event-stream",
              body: ": connected\n\n",
            })
          else if (
            [
              "/api/v1/organization-types",
              "/api/v1/public/qualifications",
              "/api/v1/public/volunteer-terms",
              "/api/v1/me/notifications",
            ].includes(p)
          )
            data = []
          else {
            unexpected.push(`${method} ${p}`)
            return route.fulfill({
              status: 500,
              json: { detail: "Unexpected fixture endpoint" },
            })
          }
          await route.fulfill({
            status:
              p === "/api/v1/auth/register" ||
              p === "/api/v1/coordinator-applications"
                ? 201
                : 200,
            json: { success: true, data, meta },
          })
        })
        const page = await context.newPage()
        page.setDefaultTimeout(30000)
        page.on("pageerror", (e) => errors.push(e.message))
        try {
          await page.goto(`${web}/register/${kind}-coordinator`, {
            waitUntil: "domcontentloaded",
            timeout: 90000,
          })
          await page
            .getByLabel("First name", { exact: false })
            .fill("Applicant")
          check(
            (await page.locator("#dateOfBirth").count()) === 0,
            "Public coordinator signup omits application details"
          )
          await page
            .getByLabel("Email address", { exact: false })
            .fill(identity.email)
          await page.locator("#password").fill("synthetic-password-123")
          await page.locator("#confirmPassword").fill("synthetic-password-123")
          await page
            .getByRole("button", { name: "Create account", exact: true })
            .click()
          const code = page.getByLabel("Verification code", { exact: true })
          await code.fill("001234")
          check(
            intent === kind && otp === 1,
            "Coordinator intent is recorded before automatic OTP"
          )
          await page.reload({ waitUntil: "domcontentloaded" })
          await code.fill("001234")
          check(
            otp === 1 && created === 1,
            "Refresh retains coordinator intent without resending or recreating"
          )
          await page
            .getByRole("button", { name: "Verify email", exact: true })
            .click()
          await page.waitForURL(
            `**/dashboard/my-coordinator-applications/${kind}`
          )
          await page.locator("#designation").fill("Youth mentor")
          check(
            (await page.locator("#firstName").inputValue()) === "Applicant",
            "Application prefills the saved profile"
          )
          await page
            .getByRole("button", { name: "Save and close", exact: true })
            .click()
          await page.waitForURL("**/dashboard/my-coordinator-applications")
          await page
            .getByRole("button", { name: "Discard draft", exact: true })
            .click()
          await page
            .getByRole("button", { name: "Keep draft", exact: true })
            .click()
          check(
            draft !== null,
            "Dismissed discard confirmation retains the draft"
          )
          await page
            .getByRole("link", { name: "Continue application", exact: true })
            .click()
          await page.locator("#designation").waitFor()
          check(
            (await page.locator("#designation").inputValue()) ===
              "Youth mentor",
            "Incomplete application resumes from My applications"
          )
          await page.locator("#dateOfBirth").fill("2000-10-30")
          await page.getByRole("combobox", { name: /Gender/ }).click()
          await page.getByRole("option", { name: "Other", exact: true }).click()
          await page.locator("#phone").fill("17123456")
          await page
            .getByRole("button", { name: "Save and continue", exact: true })
            .click()
          await page.getByRole("combobox", { name: /Country/ }).waitFor()
          await page.reload({ waitUntil: "domcontentloaded" })
          await page.getByRole("combobox", { name: /Country/ }).click()
          check(
            (await page.locator("#dateOfBirth").count()) === 0,
            "Refresh resumes at the saved scope step"
          )
          await page
            .getByRole("option", { name: "Bhutan", exact: true })
            .click()
          await page.getByRole("combobox", { name: /Dzongkhag/ }).click()
          await page
            .getByRole("option", { name: "Thimphu", exact: true })
            .click()
          if (kind === "cluster")
            await page
              .getByRole("combobox", { name: "Organization", exact: true })
              .click()
          await page
            .getByRole("option", { name: "Approved School", exact: true })
            .click()
          await page
            .getByRole("button", { name: "Save and continue", exact: true })
            .click()
          await page
            .locator("#reason")
            .fill("I want to support young volunteers.")
          await page.locator("#expressionOfInterest").setInputFiles({
            name: "appointment.pdf",
            mimeType: "application/pdf",
            buffer: Buffer.from("%PDF-1.4\nSynthetic test document\n%%EOF"),
          })
          await page.getByText("appointment.pdf", { exact: true }).waitFor()
          await page
            .getByRole("button", { name: "Save and close", exact: true })
            .click()
          await page.waitForURL("**/dashboard/my-coordinator-applications")
          await page
            .getByRole("link", { name: "Continue application", exact: true })
            .click()
          await page
            .getByText("Saved privately with your draft", { exact: true })
            .waitFor()
          check(
            uploads === 1,
            "Saved document is retained without another upload"
          )
          check(!submitted, "Saving a draft never submits for review")
          await page
            .getByRole("button", { name: "Save and review", exact: true })
            .click()
          await page
            .getByRole("button", { name: "Submit application", exact: true })
            .waitFor()
          const geometry = await page.evaluate(() => ({
            overflow: document.documentElement.scrollWidth > innerWidth,
            storage: localStorage.length + sessionStorage.length,
          }))
          check(
            !geometry.overflow && geometry.storage === 0,
            "Editor fits the viewport and persists no browser credentials"
          )
          await page.evaluate(() => window.scrollTo(0, 0))
          await page.screenshot({
            path: path.join(output, `${kind}-review-${width}.png`),
            fullPage: true,
            animations: "disabled",
          })
          await page
            .getByRole("button", { name: "Submit application", exact: true })
            .click()
          await page
            .getByRole("heading", {
              name: "Application submitted",
              exact: true,
            })
            .waitFor()
          check(
            submitted.status === "PENDING" &&
              draft === null &&
              identity.roles.length === 0,
            "Submission awaits approval and grants no coordinator role"
          )
          check(uploads === 1, "Review and submission reuse the saved document")
          await page
            .getByRole("button", {
              name: "View application status",
              exact: true,
            })
            .click()
          await page.waitForURL("**/dashboard/my-coordinator-applications")
          check(
            created === 1,
            "Dashboard application never creates another account"
          )
          await page
            .getByRole("link", {
              name:
                kind === "cluster"
                  ? "Apply as a Cluster Coordinator"
                  : "Apply as a Dzongkhag Coordinator",
              exact: true,
            })
            .click()
          await page.locator("#designation").waitFor()
          await page
            .getByRole("button", { name: "Save and close", exact: true })
            .click()
          await page.waitForURL("**/dashboard/my-coordinator-applications")
          await page
            .getByRole("button", { name: "Discard draft", exact: true })
            .click()
          await page
            .getByRole("alertdialog")
            .getByRole("button", { name: "Discard draft", exact: true })
            .click()
          await page.getByRole("alertdialog").waitFor({ state: "hidden" })
          await page
            .getByRole("link", { name: "Continue application", exact: true })
            .waitFor({ state: "detached" })
          check(
            draft === null && submitted.status === "PENDING",
            "Confirmed discard removes only the draft and preserves submitted applications"
          )
          check(unexpected.length === 0, `Unexpected endpoints: ${unexpected}`)
          check(errors.length === 0, `Browser errors: ${errors}`)
        } catch (error) {
          await page.screenshot({
            path: path.join(output, `${kind}-failure-${width}.png`),
            fullPage: true,
          })
          throw error
        } finally {
          await context.close()
        }
      }
  } finally {
    await browser.close()
  }
  console.log(
    `${checks} coordinator signup/draft/submit checks passed at 1440, 768 and 320px.`
  )
}
main().catch((error) => {
  console.error(error)
  process.exitCode = 1
})
