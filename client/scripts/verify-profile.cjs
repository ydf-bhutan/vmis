// Synthetic browser fixtures: no real accounts, profile writes, uploads or emails.
const assert = require("node:assert/strict")
const fs = require("node:fs")
const path = require("node:path")
const { chromium } = require("@playwright/test")
const web =
  process.env.PROFILE_TEST_WEB ||
  process.env.PORTFOLIO_TEST_WEB ||
  "http://127.0.0.1:3000"
const output = path.resolve(__dirname, "../test-results/profile")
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
      : [1440, 768, 320])
      for (const kind of ["volunteer", "applicant"]) {
        const identity = {
          id: "10000000-0000-4000-8000-000000000001",
          email: "profile@example.test",
          username: "profile_user",
          first_name: "Pema",
          middle_name: null,
          last_name: "Dorji",
          full_name: "Pema Dorji",
          status: "ACTIVE",
          permissions: ["profile.read", "profile.update", "files.upload"],
        }
        const country = {
          id: "10000000-0000-4000-8000-000000000002",
          name: kind === "volunteer" ? "Bhutan" : "India",
          iso2: kind === "volunteer" ? "BT" : "IN",
          structured_locations_enabled: kind === "volunteer",
        }
        const types = [
          { id: "district-type", code: "DZONGKHAG", name: "Dzongkhag" },
          { id: "gewog-type", code: "GEWOG", name: "Gewog" },
          { id: "chiwog-type", code: "CHIWOG", name: "Chiwog" },
        ]
        const locations =
          kind === "volunteer"
            ? [
                {
                  id: "10000000-0000-4000-8000-000000000040",
                  name: "Tsirang",
                  location_type_id: "district-type",
                  type_code: "DZONGKHAG",
                  country_id: country.id,
                  parent_id: null,
                },
                {
                  id: "10000000-0000-4000-8000-000000000041",
                  name: "Tsholingkhar",
                  location_type_id: "gewog-type",
                  type_code: "GEWOG",
                  country_id: country.id,
                  parent_id: "10000000-0000-4000-8000-000000000040",
                },
                {
                  id: "10000000-0000-4000-8000-000000000042",
                  name: "Droobchhug",
                  location_type_id: "chiwog-type",
                  type_code: "CHIWOG",
                  country_id: country.id,
                  parent_id: "10000000-0000-4000-8000-000000000041",
                },
              ]
            : []
        const qualification = {
          id: "10000000-0000-4000-8000-000000000003",
          name: "Degree",
        }
        const profile = {
          first_name: "Pema",
          middle_name: null,
          last_name: "Dorji",
          date_of_birth: kind === "applicant" ? null : "2005-01-01",
          gender: kind === "applicant" ? null : "OTHER",
          phone: kind === "applicant" ? null : "+97517123456",
          country_id: country.id,
          location_id: locations.at(-1)?.id ?? null,
          marital_status: null,
          address_text: null,
        }
        const participation = {
          qualification_id: null,
          qualification: null,
          volunteer_term_id: null,
          volunteer_term: null,
          skills: ["Teamwork"],
          interests: [],
          education_details: null,
          motivation: "Serve my community",
        }
        const roles = [
          {
            id: kind,
            code: kind === "volunteer" ? "VOLUNTEER" : "APPLICANT",
            name: kind === "volunteer" ? "Volunteer" : "Applicant",
          },
        ]
        const eligibility = {
          email_verified: true,
          volunteer_role: kind === "volunteer",
          consent_required: false,
          consent_status: null,
          organization_membership_status: null,
          eligible_for_participation: false,
          blocking_reasons: [],
        }
        const organization = {
          id: "10000000-0000-4000-8000-000000000004",
          name: "YDF Community",
          country_id: country.id,
          location_id: locations[0]?.id ?? null,
        }
        let membership = null
        let hasProgramme = kind !== "applicant"
        const data = () => ({
          account: identity,
          roles,
          profile,
          participation: hasProgramme ? participation : null,
          country,
          location_path: locations,
          membership,
          organization_setup: {
            complete: Boolean(membership),
            required: true,
            pending_request_id: null,
            pending_request_name: null,
          },
          eligibility,
          organization_assignments: [],
          administrative_area_assignments: [],
        })
        const context = await browser.newContext({
          viewport: { width, height: 1000 },
          reducedMotion: "reduce",
        })
        const unexpected = [],
          errors = [],
          writes = []
        let failSave = kind === "volunteer",
          failSetup = kind === "applicant",
          failOrganization = true,
          failDraft = true,
          failFinish = true,
          draft = null,
          failRead = false
        await context.route("**/api/v1/**", async (route) => {
          const req = route.request(),
            p = new URL(req.url()).pathname,
            method = req.method()
          let result
          if (p === "/api/v1/auth/me") result = identity
          else if (p === "/api/v1/files/uploads" && method === "POST") {
            const body = req.postDataJSON()
            check(
              body.purpose === "ORGANIZATION_LOGO" &&
                body.content_type === "image/png",
              "Logo upload uses its image policy"
            )
            result = {
              upload_type: "SINGLE",
              upload_session_id: "logo-upload",
              upload_url: "https://profile-storage.example.test/logo",
              required_headers: { "Content-Type": "image/png" },
            }
          } else if (p === "/api/v1/files/uploads/logo-upload/complete")
            result = {
              id: "10000000-0000-4000-8000-000000000090",
              status: "READY",
            }
          else if (
            p ===
            "/api/v1/files/10000000-0000-4000-8000-000000000090/download-url"
          )
            result = {
              file_id: "10000000-0000-4000-8000-000000000090",
              download_url: "https://profile-storage.example.test/logo-preview",
            }
          else if (p === "/api/v1/auth/refresh")
            result = { access_token: "synthetic-profile-access" }
          else if (p === "/api/v1/me/portfolio/draft" && method === "GET")
            result = draft
          else if (p === "/api/v1/me/portfolio/draft" && method === "PUT") {
            const body = req.postDataJSON()
            check(
              body.version === (draft?.version ?? 0),
              "Draft save uses current version"
            )
            check(
              !("password" in body.data.personal) && !("roles" in body.data),
              "Draft excludes credentials and privileges"
            )
            if (failDraft) {
              failDraft = false
              return route.fulfill({
                status: 503,
                json: { detail: "Could not save draft" },
              })
            }
            draft = {
              ...body,
              id: "owned-draft",
              version: body.version + 1,
              supporting_file_name: null,
            }
            result = draft
          } else if (
            p === "/api/v1/me/portfolio/draft/finish" &&
            method === "POST"
          ) {
            check(
              req.postDataJSON().version === draft.version,
              "Finish uses current draft version"
            )
            if (failFinish) {
              failFinish = false
              return route.fulfill({
                status: 503,
                json: { detail: "Could not finish profile" },
              })
            }
            const personal = draft.data.personal
            Object.assign(profile, {
              first_name: personal.firstName,
              middle_name: personal.middleName || null,
              last_name: personal.lastName || null,
              date_of_birth: personal.dateOfBirth,
              gender: personal.gender.toUpperCase().replaceAll(" ", "_"),
              phone: personal.phone,
              country_id: personal.country || null,
              location_id: personal.locationId || null,
              address_text: personal.address || null,
            })
            membership = {
              organization_id: organization.id,
              organization_name: organization.name,
              status: "PENDING",
            }
            draft = null
            result = data()
          } else if (
            p === "/api/v1/me/portfolio/organization" &&
            method === "PUT"
          ) {
            const body = req.postDataJSON()
            check(
              body.organization_id === organization.id &&
                Object.keys(body).length === 1,
              "Organization step submits only the selected organization"
            )
            if (failOrganization) {
              failOrganization = false
              return route.fulfill({
                status: 503,
                json: { detail: "Could not save organization" },
              })
            }
            membership = {
              organization_id: organization.id,
              organization_name: organization.name,
              status: "PENDING",
            }
            writes.push({ path: p, body })
            result = data()
          } else if (p === "/api/v1/me/portfolio" && method === "PUT") {
            const body = req.postDataJSON()
            check(
              !("user_id" in body) &&
                !("username" in body.personal) &&
                !("participation" in body),
              "Combined profile writes contain only owner profile details"
            )
            if (failSetup) {
              failSetup = false
              return route.fulfill({
                status: 503,
                json: { detail: "Could not save complete profile" },
              })
            }
            Object.assign(profile, body.personal)
            Object.assign(
              identity,
              Object.fromEntries(
                ["first_name", "middle_name", "last_name"].map((key) => [
                  key,
                  body.personal[key],
                ])
              )
            )
            identity.full_name = [
              identity.first_name,
              identity.middle_name,
              identity.last_name,
            ]
              .filter(Boolean)
              .join(" ")
            writes.push({ path: p, body })
            result = data()
          } else if (p === "/api/v1/me/portfolio") {
            if (failRead) {
              return route.fulfill({
                status: 503,
                json: { detail: "Temporary profile failure" },
              })
            }
            result = data()
          } else if (p === "/api/v1/me/account" && method === "PATCH") {
            const body = req.postDataJSON()
            writes.push({ path: p, body })
            check(
              !("user_id" in body) && !("qualification_id" in body),
              "Identity writes exclude programme and target-user fields"
            )
            Object.assign(identity, body)
            Object.assign(
              profile,
              Object.fromEntries(
                Object.entries(body).filter(([key]) => key !== "username")
              )
            )
            identity.full_name = [
              identity.first_name,
              identity.middle_name,
              identity.last_name,
            ]
              .filter(Boolean)
              .join(" ")
            result = {}
          } else if (p === "/api/v1/me/account")
            result = {
              account: identity,
              roles,
              email_verified_at: "2026-01-01T00:00:00Z",
              last_login_at: null,
              password_changed_at: null,
              created_at: "2026-01-01T00:00:00Z",
            }
          else if (
            p === "/api/v1/me/portfolio/personal" &&
            method === "PATCH"
          ) {
            const body = req.postDataJSON()
            if (failSave) {
              failSave = false
              return route.fulfill({
                status: 503,
                json: { detail: "Could not save personal details" },
              })
            }
            check(
              !("first_name" in body) && !("qualification_id" in body),
              "Personal writes exclude name and education"
            )
            writes.push({ path: p, body })
            Object.assign(profile, body)
            result = profile
          } else if (
            p === "/api/v1/me/portfolio/participation" &&
            method === "PATCH"
          ) {
            const body = req.postDataJSON()
            writes.push({ path: p, body })
            Object.assign(participation, body)
            hasProgramme = true
            if (body.qualification_id)
              participation.qualification = qualification.name
            result = participation
          } else if (p === "/api/v1/locations/countries") result = [country]
          else if (p === `/api/v1/locations/countries/${country.id}/hierarchy`)
            result = { country, types, parent_rules: [] }
          else if (p === "/api/v1/locations/roots")
            result = locations.slice(0, 1)
          else if (p === "/api/v1/locations/areas")
            result = locations.slice(0, 1)
          else if (p.startsWith("/api/v1/locations/") && p.endsWith("/path"))
            result = { country, locations }
          else if (
            p.startsWith("/api/v1/locations/") &&
            p.endsWith("/children")
          )
            result = locations.filter(
              (row) => row.parent_id === p.split("/")[4]
            )
          else if (p === `/api/v1/locations/countries/${country.id}`)
            result = country
          else if (p === "/api/v1/public/qualifications")
            result = [qualification]
          else if (p.startsWith("/api/v1/public/")) result = []
          else if (p === "/api/v1/organizations") {
            const params = new URL(req.url()).searchParams
            const page = Number(params.get("page")),
              size = Number(params.get("page_size"))
            check(
              size === 20 && page >= 1,
              "Picker requests bounded server pages"
            )
            const rows = [
              organization,
              ...Array.from({ length: 44 }, (_, index) => ({
                ...organization,
                id: `20000000-0000-4000-8000-${String(index + 1).padStart(12, "0")}`,
                name: `YDF Network ${String(index + 1).padStart(2, "0")}`,
              })),
            ].filter((row) =>
              row.name
                .toLowerCase()
                .includes((params.get("search") ?? "").trim().toLowerCase())
            )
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
          } else if (p === "/api/v1/organization-types") result = []
          else if (p === "/api/v1/me/volunteer-consent")
            return route.fulfill({
              status: 404,
              json: { detail: "Consent not found" },
            })
          else if (p === "/api/v1/onboarding/options")
            result = {
              consent_policy: "NONE",
              allow_independent_volunteers: false,
              membership_requires_verification: true,
              coordinator_documents_required: false,
              coordinator_email_verification_required: true,
            }
          else if (p === "/api/v1/me/notifications/unread-count")
            result = { count: 0 }
          else if (p === "/api/v1/me/notifications/stream")
            return route.fulfill({
              contentType: "text/event-stream",
              body: ": connected\n\n",
            })
          else if (p === "/api/v1/me/notifications") result = []
          else {
            unexpected.push(`${method} ${p}`)
            return route.fulfill({
              status: 500,
              json: { detail: "Unexpected fixture request" },
            })
          }
          return route.fulfill({
            json: {
              success: true,
              data: result,
              meta: {
                page: 1,
                page_size: 100,
                total_items: Array.isArray(result) ? result.length : 0,
                total_pages: 1,
                has_next: false,
                has_previous: false,
              },
            },
          })
        })
        const page = await context.newPage()
        await context.route(
          "https://profile-storage.example.test/**",
          async (route) => {
            check(
              !route.request().headers()["authorization"],
              "Storage upload excludes API credentials"
            )
            return route.fulfill({
              status: 200,
              contentType: "image/png",
              body: Buffer.from(
                "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+a9eUAAAAASUVORK5CYII=",
                "base64"
              ),
            })
          }
        )
        page.on("pageerror", (e) => errors.push(e.message))
        const suffix = kind === "applicant" ? "?application=cluster" : ""
        await page.goto(`${web}/dashboard/profile${suffix}`)
        await page
          .getByRole("heading", { name: "My profile", exact: true })
          .waitFor()
        if (kind === "volunteer")
          await page.getByText("Serve my community", { exact: true }).waitFor()
        check(
          (await page
            .getByRole("tab", { name: "Volunteer registration" })
            .count()) === 0,
          "No registration-role tabs"
        )
        if (kind === "applicant") {
          await page
            .getByRole("heading", {
              name: "Complete your profile",
              exact: true,
            })
            .waitFor()
          check(
            (await page
              .getByRole("heading", { name: "Complete your profile" })
              .count()) === 1,
            "Incomplete applicants get a profile completion prompt"
          )
          check(
            (await page
              .getByRole("heading", { name: "Participation", exact: true })
              .count()) === 0,
            "Applicants are not prompted to volunteer"
          )
        }
        await page
          .getByRole("link", { name: "Complete details", exact: true })
          .click()
        await page.waitForURL(`**/dashboard/profile/complete${suffix}`)
        await page.getByRole("tab", { name: /^Personal/ }).click()
        const setupPhone = () =>
          page.getByRole("textbox", { name: /^Contact number/ })
        await setupPhone().fill("12")
        await page
          .getByRole("tab", { name: "Organization / Institution", exact: true })
          .click()
        for (const name of [/Country/, /Dzongkhag/, /Gewog/, /Chiwog/]) {
          check(
            (await page
              .getByRole("tabpanel")
              .getByRole("combobox", { name })
              .count()) === 0,
            "Profile organization has no geography selectors"
          )
        }
        await page
          .getByRole("button", {
            name: "Request to add an organization",
            exact: true,
          })
          .click()
        await page.getByRole("combobox", { name: /^Country/ }).click()
        await page
          .getByRole("option", { name: country.name, exact: true })
          .click()
        check(
          (await page.getByRole("combobox", { name: /^Country/ }).count()) ===
            1,
          "New organization requests collect country"
        )
        check(
          (await page.getByRole("combobox", { name: /^Dzongkhag/ }).count()) ===
            (kind === "volunteer" ? 1 : 0),
          "New organization requests show the country hierarchy"
        )
        check(
          (await page
            .getByRole("textbox", { name: /Organization address/ })
            .count()) === 0,
          "Organization address uses only the selected geography"
        )
        await page.getByLabel("Organization logo (optional)").setInputFiles({
          name: "logo.png",
          mimeType: "image/png",
          buffer: Buffer.from(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+a9eUAAAAASUVORK5CYII=",
            "base64"
          ),
        })
        await page
          .getByRole("button", { name: "Remove logo", exact: true })
          .waitFor()
        check(
          await page
            .getByText(
              "Static JPEG or PNG, up to 2 MB and 2048 × 2048 pixels. Your logo stays private until the organization is approved.",
              { exact: true }
            )
            .isVisible(),
          "Logo limits are displayed"
        )
        await page.screenshot({
          path: path.join(
            output,
            `setup-organization-request-${kind}-${width}.png`
          ),
          fullPage: true,
        })
        await page
          .getByRole("button", {
            name: "Use a listed organization",
            exact: true,
          })
          .click()
        await page
          .getByRole("combobox", {
            name: "Organization / Institution",
            exact: true,
          })
          .click()
        await page.getByText("Page 1 of 3", { exact: true }).waitFor()
        check(
          (await page.getByRole("option").count()) === 20,
          "First organization page contains 20 results"
        )
        await page
          .getByRole("button", { name: "Next organization page", exact: true })
          .click()
        await page.getByText("Page 2 of 3", { exact: true }).waitFor()
        check(
          (await page.getByRole("option").count()) === 20,
          "Second organization page contains 20 results"
        )
        const popup = page.locator('[data-slot="combobox-content"]')
        const bounds = await popup.boundingBox()
        check(
          bounds && bounds.x >= -1 && bounds.x + bounds.width <= width + 1,
          "Organization popup fits viewport"
        )
        await page.screenshot({
          path: path.join(output, `organization-picker-${kind}-${width}.png`),
          fullPage: true,
          animations: "disabled",
        })
        await page
          .getByRole("combobox", { name: "Search organizations", exact: true })
          .fill("Community")
        await page
          .getByRole("option", { name: organization.name, exact: true })
          .waitFor()
        check(
          (await page.getByRole("option").count()) === 1,
          "Search resets to the first server page"
        )
        await page
          .getByRole("option", { name: organization.name, exact: true })
          .click()
        await page.getByRole("tab", { name: /^Personal/ }).click()
        check(
          (await setupPhone().inputValue()) === "12",
          "Incomplete personal entries survive tab switching"
        )
        await page.getByRole("tab", { name: "Review", exact: true }).click()
        await page
          .getByText(
            "Some required details are still missing. You can save this draft now and finish later."
          )
          .waitFor()
        await page
          .getByRole("button", { name: "Save progress", exact: true })
          .click()
        await page
          .getByRole("alert")
          .filter({ hasText: "Could not save draft" })
          .waitFor()
        await page
          .getByRole("button", { name: "Save progress", exact: true })
          .click()
        await page
          .getByRole("status")
          .filter({ hasText: "Progress saved" })
          .waitFor()
        check(
          draft.data.personal.phone === "+97512",
          "Partial phone saves without final validation"
        )
        check(
          !membership && profile.phone !== "+97512",
          "Draft save leaves submitted profile unchanged"
        )
        await page.getByRole("button", { name: "Cancel", exact: true }).click()
        await page.waitForURL(`**/dashboard/profile${suffix}`)
        await page
          .getByRole("link", { name: "Complete details", exact: true })
          .click()
        await page.getByRole("tab", { name: "Review", exact: true }).waitFor()
        check(
          (await page
            .getByRole("tab", { name: "Review", exact: true })
            .getAttribute("aria-selected")) === "true",
          "Saved tab resumes after reopening"
        )
        await page.getByRole("tab", { name: /^Personal/ }).click()
        check(
          (await setupPhone().inputValue()) === "12",
          "Incomplete phone resumes from saved draft"
        )
        await page
          .getByLabel("Date of birth", { exact: false })
          .fill("2005-01-01")
        await page.getByRole("combobox", { name: /Gender/ }).click()
        await page.getByRole("option", { name: "Other", exact: true }).click()
        await setupPhone().fill("17123456")
        check(
          (await page.getByLabel("Skills", { exact: true }).count()) === 0 &&
            (await page.getByLabel("Interests", { exact: true }).count()) === 0,
          "No skills or interests requirement"
        )
        await page.screenshot({
          path: path.join(output, `setup-personal-${kind}-${width}.png`),
          fullPage: true,
        })
        await page
          .getByRole("tab", { name: "Organization / Institution", exact: true })
          .click()
        check(
          (
            await page
              .getByRole("combobox", {
                name: "Organization / Institution",
                exact: true,
              })
              .innerText()
          ).includes(organization.name),
          "Saved organization selection resumes"
        )
        await page.screenshot({
          path: path.join(output, `setup-organization-${kind}-${width}.png`),
          fullPage: true,
        })
        check(
          await page.evaluate(
            () => document.documentElement.scrollWidth <= window.innerWidth + 1
          ),
          `Draft tabs and actions fit at ${width}px`
        )
        await page.getByRole("tab", { name: "Review", exact: true }).click()
        await page.screenshot({
          path: path.join(output, `setup-review-${kind}-${width}.png`),
          fullPage: true,
        })
        await page
          .getByRole("button", { name: "Finish profile", exact: true })
          .click()
        await page
          .getByRole("alert")
          .filter({ hasText: "Could not finish profile" })
          .waitFor()
        check(
          Boolean(draft) && !membership,
          "Failed finish retains saved draft without submitting affiliation"
        )
        await page
          .getByRole("button", { name: "Finish profile", exact: true })
          .click()
        await page.waitForURL(`**/dashboard/profile${suffix}`)
        await page.reload()
        await page.getByText(organization.name, { exact: true }).waitFor()
        check(
          (await page
            .getByRole("heading", {
              name: "Complete your profile",
              exact: true,
            })
            .count()) === 0,
          "Personal and organization details satisfy completion"
        )
        await page
          .getByRole("link", { name: "Edit personal details", exact: true })
          .click()
        await page
          .getByRole("heading", { name: "Current address", exact: true })
          .waitFor()
        if (kind === "volunteer") {
          await page
            .getByText("Bhutan / Tsirang / Tsholingkhar / Droobchhug", {
              exact: true,
            })
            .waitFor()
          check(
            (await page.locator("textarea").count()) === 0,
            "Bhutan uses only the structured current address"
          )
        } else {
          check(
            (await page.getByLabel("Address details (optional)").count()) === 1,
            "International current addresses retain optional details"
          )
        }
        await page
          .getByRole("combobox", { name: /Contact number country code/ })
          .click()
        await page
          .getByRole("combobox", {
            name: "Contact number country search",
            exact: true,
          })
          .fill("India")
        await page.getByRole("option", { name: /^India\b/ }).click()
        const phone = page.getByRole("textbox", {
          name: "Contact number",
          exact: true,
        })
        await phone.fill("123")
        await page
          .getByRole("button", { name: "Save changes", exact: true })
          .click()
        await page
          .getByText("Enter a valid phone number for India (+91).", {
            exact: true,
          })
          .waitFor()
        check(
          !writes.some((write) => write.path.endsWith("/personal")),
          "Invalid selected-country phone numbers cannot save"
        )
        await page
          .getByRole("textbox", { name: "Contact number", exact: true })
          .fill("+97517234567")
        if (kind === "applicant") {
          await page
            .getByLabel("Date of birth", { exact: false })
            .fill("2005-01-01")
          await page
            .getByRole("combobox", { name: "Gender", exact: true })
            .click()
          await page.getByRole("option", { name: "Other", exact: true }).click()
        }
        await page
          .getByRole("button", { name: "Save changes", exact: true })
          .click()
        if (kind === "volunteer") {
          await page
            .getByRole("alert")
            .filter({ hasText: "Could not save personal details" })
            .waitFor()
            .catch(async (error) => {
              await page.screenshot({
                path: path.join(output, `failed-personal-${width}.png`),
                fullPage: true,
              })
              console.error({
                width,
                kind,
                alerts: await page.getByRole("alert").allTextContents(),
                number: await phone.inputValue(),
                writes,
              })
              throw error
            })
          check(
            (await page
              .getByRole("textbox", { name: "Contact number", exact: true })
              .inputValue()) === "17234567",
            "Failed saves retain entered values"
          )
          await page
            .getByRole("button", { name: "Save changes", exact: true })
            .click()
        }
        await page.waitForURL((url) => url.pathname === "/dashboard/profile")
        await page.reload()
        await page.getByText("+97517234567", { exact: true }).waitFor()
        check(writes.length > 0, "Saved details persist after refresh")
        if (kind === "applicant")
          check(
            (await page
              .getByRole("link", { name: "Continue application", exact: true })
              .getAttribute("href")) ===
              "/dashboard/my-coordinator-applications/cluster",
            "Profile completion retains the coordinator destination"
          )
        await page
          .getByRole("link", {
            name: "Edit experience & interests",
            exact: true,
          })
          .click()
        await page
          .getByRole("combobox", { name: "Highest qualification", exact: true })
          .click()
        await page.getByRole("option", { name: "Degree", exact: true }).click()
        await page
          .getByLabel("Reason for joining Y-VIA", { exact: true })
          .fill("A saved profile motivation")
        await page
          .getByRole("button", { name: "Save programme details", exact: true })
          .click()
        await page.waitForURL((url) => url.pathname === "/dashboard/profile")
        await page
          .getByText("A saved profile motivation", { exact: true })
          .waitFor()
        await page.getByText("Degree", { exact: true }).waitFor()
        await page.getByRole("link", { name: "Edit name", exact: true }).click()
        await page.getByLabel("First name", { exact: false }).fill("Updated")
        check(
          (await page.getByLabel("Username", { exact: false }).count()) === 0,
          "Name editor excludes sign-in username"
        )
        await page
          .getByRole("button", { name: "Save changes", exact: true })
          .click()
        await page.waitForURL((url) => url.pathname === "/dashboard/profile")
        await page
          .getByRole("heading", { name: "Updated Dorji", exact: true })
          .waitFor()
        for (const route of [
          "profile",
          "profile/edit",
          "profile/programme",
          "profile/identity",
          "profile/photo",
          "settings",
          "settings/edit",
        ]) {
          await page.goto(`${web}/dashboard/${route}`)
          await page.locator("main").last().waitFor()
          await page.waitForTimeout(250)
          check(
            await page.evaluate(
              () =>
                document.documentElement.scrollWidth <= window.innerWidth + 1
            ),
            `No overflow on ${route} at ${width}px`
          )
          const geometry = await page
            .locator("main")
            .last()
            .evaluate((element) => {
              const box = element.getBoundingClientRect()
              const parent = element.parentElement.getBoundingClientRect()
              return {
                width: box.width,
                parentWidth: parent.width,
                centerOffset: Math.abs(
                  box.x + box.width / 2 - parent.x - parent.width / 2
                ),
              }
            })
          check(
            geometry.centerOffset <= 1,
            `${route} is centered in the dashboard at ${width}px`
          )
          if (
            [
              "profile/edit",
              "profile/programme",
              "profile/identity",
              "profile/photo",
              "settings/edit",
            ].includes(route)
          ) {
            check(
              Math.abs(geometry.width - Math.min(900, geometry.parentWidth)) <=
                1,
              `${route} matches the catalog editor width at ${width}px`
            )
          }
          if (route === "settings") {
            check(
              (await page
                .getByText("A saved profile motivation", { exact: true })
                .count()) === 0,
              "Settings excludes programme information"
            )
            check(
              (await page
                .getByRole("tab", { name: "Security", exact: true })
                .count()) === 1,
              "Settings retains security"
            )
          }
          await page.screenshot({
            path: path.join(
              output,
              `${kind}-${route.replace("/", "-")}-${width}.png`
            ),
            fullPage: true,
          })
        }
        await page.goto(`${web}/dashboard/portfolio?application=dzongkhag`)
        await page.waitForURL("**/dashboard/profile?application=dzongkhag")
        check(true, "Legacy portfolio links redirect with application intent")
        if (width === 320) {
          identity.first_name = "W".repeat(100)
          identity.full_name = `${identity.first_name} Dorji`
          identity.email = `${"long".repeat(40)}@example.test`
          roles[0].name = "R".repeat(90)
          participation.skills = ["S".repeat(100)]
          await page.reload()
          await page
            .locator("main")
            .getByText(identity.email, { exact: true })
            .waitFor()
          check(
            await page.evaluate(
              () =>
                document.documentElement.scrollWidth <= window.innerWidth + 1
            ),
            "Long names, email, roles and skills wrap at 320px"
          )
        }
        failRead = true
        await page.goto(`${web}/dashboard/profile`)
        await page
          .getByRole("heading", {
            name: "Your profile could not be loaded",
            exact: true,
          })
          .waitFor()
        failRead = false
        await page
          .getByRole("button", { name: "Try again", exact: true })
          .click()
        await page
          .locator("main")
          .getByText(identity.email, { exact: true })
          .waitFor()
        check(true, "Profile load failure has a working retry")
        check(
          errors.length === 0,
          `No browser exceptions: ${errors.join("; ")}`
        )
        check(
          unexpected.length === 0,
          `No unexpected API calls: ${unexpected.join("; ")}`
        )
        await context.close()
      }
  } finally {
    await browser.close()
  }
  console.log(`Combined profile browser checks passed: ${checks}`)
}
main().catch((error) => {
  console.error(error)
  process.exitCode = 1
})
