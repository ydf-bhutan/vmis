// UI checks use synthetic HTTP fixtures. Database/scope tests live in server/tests.
const assert = require("node:assert/strict")
const path = require("node:path")
const fs = require("node:fs")
const { chromium, expect } = require("@playwright/test")
const web = process.env.MEMBERSHIP_TEST_WEB || "http://127.0.0.1:3000"
const output = path.resolve(
  __dirname,
  "../../server/tmp/membership-review-browser"
)
const id = (n) => `10000000-0000-4000-8000-${String(n).padStart(12, "0")}`
const date = "2026-11-01T06:00:00Z"
const avatarImage = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAFAAAABQCAIAAAABc2X6AAABe0lEQVR4nOXbwU0DMRSE4fEvuuNCEZRFEbnQBxXQBA1QAChy7DdvNzvfMVGeZ2RHq+wq4+f7S0lQGBQGhUFhUBgUBoVBYVAYFAaFeWle7/b++vfFt4/PtgCj58fDvz0PaT7chSerttXmbG2XP3V84dtGbl9nTHP3E5s64xhaldXRmfKJtSnLO6Mw1I5zHMLamSgMCkPhLN/Fs3AyCoPCoDAoDAqDwlA4y/fDvXAyCoPCUDvOcaprZ6IwnHxDyo8MMqhK6fiCII/9rKaLHLLZSey7pCOntdzWJw8j7dkSajHTpOcZ4rDu8PKtGV/54ShceAuqvPmoLWy6j1dYe1QVtj7jLKzNs7StWoWT5Ghba+wc6c6qVcebZ2y7szrN6xVay0DbSg4LSWhYw+rRPCgMT729C6kwzW02nw2F4QLb+1BCFIZrbO98ThSGy2zvZFoUBoVBYbjSF3gmMwqDwqAwKAwKg8KgMCgMCoPCcP/tzr8yV7mfGYXh6ADdfgEB5YSvO610YgAAAABJRU5ErkJggg==",
  "base64"
)
const permissions = [
  "profile.read",
  "profile.update",
  "files.upload",
  "organizations.memberships.read_scoped",
  "organizations.memberships.review",
  "organizations.memberships.manage",
  "volunteers.consents.read_scoped",
  "volunteers.consents.verify",
  "volunteers.consents.reject",
  "volunteers.consents.request_revision",
  "onboarding.settings.read",
  "onboarding.settings.update",
]
const identity = {
  id: id(1),
  username: "reviewer",
  email: "reviewer@example.test",
  first_name: "Pema",
  last_name: "Dorji",
  full_name: "Pema Dorji",
  status: "ACTIVE",
  permissions,
}
const envelope = (data) => ({ success: true, data })
const paged = (data) => ({
  ...envelope(data),
  meta: {
    page: 1,
    page_size: 20,
    total_items: data.length,
    total_pages: data.length ? 1 : 0,
    has_next: false,
    has_previous: false,
  },
})
let checks = 0

async function main() {
  fs.mkdirSync(output, { recursive: true })
  const browser = await chromium.launch({ channel: "chrome", headless: true })
  try {
    for (const width of [320, 768, 1440]) {
      const context = await browser.newContext({
        viewport: { width, height: 1000 },
        reducedMotion: "reduce",
      })
      let currentIdentity = identity
      const member = {
        id: id(3),
        user_id: id(2),
        organization_id: id(4),
        organization_name: "Community institution",
        applicant_name: "Karma Wangmo",
        applicant_email: "karma@example.test",
        avatar_file_id: id(8),
        membership_type: "AFFILIATION",
        status: "PENDING",
        version: 1,
        is_primary: true,
        joined_at: null,
        left_at: null,
        approved_by_user_id: null,
        reviewed_at: null,
        review_comment: null,
        review_comment_html: null,
        created_at: date,
        updated_at: date,
      }
      const actions = []
      const consent = {
        id: id(5),
        avatar_file_id: id(8),
        volunteer_name: member.applicant_name,
        related_membership_id: member.id,
        can_review: true,
        volunteer_user_id: id(2),
        organization_id: id(4),
        status: "PENDING",
        submitted_at: date,
        reviewed_at: null,
        guardian_name: "Sonam Wangmo",
        guardian_relationship: "Parent",
        guardian_phone: "+97517123456",
        guardian_email: null,
        document_file_id: id(6),
        reviewed_by_user_id: null,
        review_comment: null,
        review_comment_html: null,
        actions: [],
        created_at: date,
        updated_at: date,
      }
      let policy = {
        version: 0,
        review_destination: "COORDINATOR",
        membership_requires_verification: true,
        consent_policy: "ALL",
        consent_age_threshold: 18,
        allow_manual_coordinator_assignment: false,
      }
      let failReview = true,
        failSettings = true
      const writes = [],
        unexpected = [],
        errors = []
      const profile = {
        user_id: id(2),
        first_name: "Karma",
        middle_name: null,
        last_name: "Wangmo",
        date_of_birth: "2008-02-01",
        gender: "FEMALE",
        phone: "+97517123456",
        country_id: null,
        location_id: null,
        marital_status: null,
        address_text: "Thimphu",
      }
      const eligibility = {
        account_active: true,
        email_verified: true,
        volunteer_role: true,
        profile_complete: true,
        age: 18,
        organization_membership_status: "PENDING",
        consent_required: true,
        consent_status: "PENDING",
        eligible_for_participation: false,
        blocking_reasons: [],
      }
      const reviewApplicant = {
        avatar_file_id: id(8),
        user_id: id(2),
        username: "karma",
        email: member.applicant_email,
        first_name: "Karma",
        last_name: "Wangmo",
        account_status: "ACTIVE",
        profile,
        volunteering: {
          qualification: "Secondary school",
          skills: ["Teamwork"],
          education_details: "Class XII",
          motivation: "Support my community",
          volunteer_term: "One year",
        },
        country_name: "Bhutan",
        address_path: ["Thimphu"],
        eligibility,
      }
      // A valid single-page synthetic PDF exercises the native browser preview.
      const objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        (() => {
          const content =
            "BT /F1 20 Tf 60 700 Td (PARENT / GUARDIAN CONSENT) Tj /F1 12 Tf 0 -42 Td (Synthetic signed document for review testing.) Tj 0 -60 Td (Guardian: Sonam Wangmo) Tj 0 -35 Td (Signature: Sonam Wangmo) Tj ET"
          return `<< /Length ${Buffer.byteLength(content)} >>\nstream\n${content}\nendstream`
        })(),
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
      ]
      let pdf = "%PDF-1.4\n"
      const offsets = [0]
      objects.forEach((obj, i) => {
        offsets.push(Buffer.byteLength(pdf))
        pdf += `${i + 1} 0 obj\n${obj}\nendobj\n`
      })
      const xref = Buffer.byteLength(pdf)
      pdf += `xref\n0 6\n0000000000 65535 f \n${offsets
        .slice(1)
        .map((offset) => String(offset).padStart(10, "0") + " 00000 n ")
        .join(
          "\n"
        )}\ntrailer\n<< /Root 1 0 R /Size 6 >>\nstartxref\n${xref}\n%%EOF`
      await context.route("https://storage.vmis.test/consent.pdf", (route) =>
        route.fulfill({
          contentType: "application/pdf",
          body: Buffer.from(pdf),
          headers: { "Content-Disposition": "inline" },
        })
      )
      await context.route(
        "https://storage.vmis.test/review-avatar.png",
        (route) =>
          route.fulfill({ contentType: "image/png", body: avatarImage })
      )
      await context.route("**/api/v1/**", async (route) => {
        const req = route.request(),
          url = new URL(req.url()),
          p = url.pathname,
          method = req.method()
        const respond = (data) => route.fulfill({ json: envelope(data) })
        if (method !== "GET" && p !== "/api/v1/auth/refresh")
          writes.push({ p, body: req.postDataJSON() })
        if (p === "/api/v1/auth/refresh")
          return respond({ access_token: "synthetic-membership-token" })
        if (p === "/api/v1/auth/me") return respond(currentIdentity)
        if (p === "/api/v1/me/portfolio")
          return respond({ account: currentIdentity })
        if (p === "/api/v1/me/notifications/unread-count")
          return respond({ count: 0 })
        if (p === "/api/v1/me/notifications/stream")
          return route.fulfill({
            contentType: "text/event-stream",
            body: ": connected\n\n",
          })
        if (p === "/api/v1/onboarding/options")
          return respond({
            consent_policy: policy.consent_policy,
            consent_age_threshold: policy.consent_age_threshold,
            allow_independent_volunteers: false,
            membership_requires_verification:
              policy.membership_requires_verification,
          })
        if (
          [
            "/api/v1/locations/countries",
            "/api/v1/organization-types",
            "/api/v1/public/qualifications",
            "/api/v1/public/volunteer-terms",
            "/api/v1/roles",
          ].includes(p)
        )
          return route.fulfill({ json: paged([]) })
        if (
          [
            `/api/v1/coordinator/organization-memberships/${member.id}/avatar-url`,
            `/api/v1/coordinator/volunteer-consents/${consent.id}/avatar-url`,
          ].includes(p)
        )
          return respond({
            file_id: id(8),
            download_url: "https://storage.vmis.test/review-avatar.png",
            expires_at: new Date(Date.now() + 300000).toISOString(),
          })
        if (p === "/api/v1/coordinator/organization-memberships")
          return route.fulfill({ json: paged([member]) })
        if (p === `/api/v1/coordinator/organization-memberships/${member.id}`)
          return respond({
            ...member,
            applicant: reviewApplicant,
            consent: {
              id: consent.id,
              status: consent.status,
              guardian_name: consent.guardian_name,
              guardian_relationship: consent.guardian_relationship,
              submitted_at: consent.submitted_at,
              reviewed_at: consent.reviewed_at,
            },
            consent_required: true,
            can_review: member.status === "PENDING",
            actions,
          })
        if (
          p ===
          `/api/v1/coordinator/organization-memberships/${member.id}/request-revision`
        ) {
          if (failReview) {
            failReview = false
            return route.fulfill({
              status: 503,
              json: { detail: "Review temporarily unavailable" },
            })
          }
          const body = req.postDataJSON()
          assert.equal(body.version, 1)
          assert(body.comment.includes("<strong>"))
          member.status = "REVISION_REQUIRED"
          member.version++
          member.review_comment_html = body.comment
          member.review_comment = "Please correct your education details."
          actions.push({
            id: id(7),
            action: "REVISION_REQUESTED",
            comment: member.review_comment,
            comment_html: body.comment,
            actor_user_id: id(1),
            created_at: date,
          })
          return respond(member)
        }
        if (
          p === `/api/v1/coordinator/volunteer-consents/${consent.id}/verify`
        ) {
          assert.equal(
            req.postDataJSON().expected_updated_at,
            consent.updated_at
          )
          consent.status = "VERIFIED"
          consent.can_review = false
          consent.updated_at = "2026-11-01T06:00:01Z"
          return respond(consent)
        }
        if (
          p ===
          `/api/v1/coordinator/volunteer-consents/${consent.id}/document-url`
        ) {
          assert.equal(url.searchParams.get("preview"), "true")
          return respond({
            download_url: "https://storage.vmis.test/consent.pdf",
            expires_at: "2099-01-01T00:00:00Z",
          })
        }
        if (p === `/api/v1/coordinator/volunteer-consents/${consent.id}`)
          return respond({
            ...consent,
            applicant: reviewApplicant,
            volunteer_name: member.applicant_name,
            organization_name: member.organization_name,
          })
        if (p === "/api/v1/coordinator/volunteer-consents")
          return route.fulfill({ json: paged([consent]) })
        if (p === "/api/v1/me/organization-memberships")
          return route.fulfill({
            json: paged(
              url.searchParams.get("current") === "false" ? [] : [member]
            ),
          })
        if (p === `/api/v1/me/organization-memberships/${member.id}`)
          return respond({ ...member, actions })
        if (p === `/api/v1/me/organization-memberships/${member.id}/resubmit`) {
          assert.equal(req.postDataJSON().version, 2)
          member.status = "PENDING"
          member.version++
          member.review_comment = member.review_comment_html = null
          return respond(member)
        }
        if (p === "/api/v1/admin/onboarding-settings") {
          if (method === "GET") return respond(policy)
          if (failSettings) {
            failSettings = false
            return route.fulfill({
              status: 409,
              json: { detail: "Settings changed; reload before saving" },
            })
          }
          policy = { ...req.postDataJSON(), version: 1 }
          return respond(policy)
        }
        unexpected.push(`${method} ${p}`)
        return route.fulfill({
          status: 500,
          json: { detail: "Unexpected synthetic endpoint" },
        })
      })
      const page = await context.newPage()
      page.setDefaultNavigationTimeout(60000)
      page.on("pageerror", (error) => errors.push(error.message))
      async function snapshot(name) {
        await page.evaluate(() =>
          window.scrollTo({ top: 0, behavior: "instant" })
        )
        assert(
          await page.evaluate(
            () => document.documentElement.scrollWidth <= innerWidth + 1
          ),
          `${name} fits ${width}px`
        )
        await page.screenshot({
          path: path.join(output, `${name}-${width}.png`),
          fullPage: true,
        })
        checks++
      }
      await page.goto(`${web}/dashboard/organization-memberships`, {
        waitUntil: "domcontentloaded",
      })
      await expect(
        page.getByRole("link", { name: member.applicant_name, exact: true })
      ).toBeVisible()
      await expect(
        page.getByRole("img", {
          name: `${member.applicant_name}'s avatar`,
          exact: true,
        })
      ).toBeVisible()
      await snapshot("review-queue")
      checks++
      await page
        .getByRole("link", {
          name: `Review ${member.applicant_name}`,
          exact: true,
        })
        .click()
      await page.waitForURL(`**/organization-memberships/${member.id}`, {
        timeout: 60000,
      })
      await expect(
        page.getByRole("button", {
          name: "View full applicant profile",
          exact: true,
        })
      ).toBeVisible({ timeout: 60000 })
      await expect(
        page.getByRole("img", {
          name: `${member.applicant_name}'s avatar`,
          exact: true,
        })
      ).toBeVisible()
      await page
        .getByRole("button", {
          name: "View full applicant profile",
          exact: true,
        })
        .click()
      await expect(page.getByText(profile.phone, { exact: true })).toBeVisible()
      await page
        .getByRole("button", {
          name: "View full applicant profile",
          exact: true,
        })
        .click()
      checks += 2
      await expect(page.getByText(profile.phone, { exact: true })).toBeHidden()
      await expect(
        page.getByText(consent.guardian_name, { exact: true })
      ).toBeVisible()
      await snapshot("review-detail")
      await expect(
        page.getByRole("heading", {
          name: "Review membership request",
          exact: true,
        })
      ).toBeVisible()
      await expect(
        page.getByRole("heading", { name: "Applicant details", exact: true })
      ).toHaveCount(0)
      assert(
        (
          await page
            .getByRole("region", {
              name: "Review membership request",
              exact: true,
            })
            .boundingBox()
        ).width <= 900
      )
      checks += 3
      const otherActions = page.getByRole("button", {
        name: "Other actions",
        exact: true,
      })
      await otherActions.focus()
      await otherActions.press("Enter")
      await expect(page.getByRole("menu")).toBeVisible()
      await expect(
        page.getByRole("menuitem", { name: "Reject membership", exact: true })
      ).toBeVisible()
      await snapshot("membership-decision-actions")
      await page
        .getByRole("menuitem", { name: "Request changes", exact: true })
        .press("Enter")
      checks += 2
      const dialog = page.getByRole("alertdialog")
      const editor = dialog.getByRole("textbox", { name: /Reason/ })
      await expect(editor).toBeVisible()
      const dialogBounds = await dialog.boundingBox()
      assert(
        dialogBounds.width <= width - 31 && dialogBounds.x >= 15,
        "Reason dialog fits the viewport with side margins"
      )
      if (width >= 1280)
        assert(
          dialogBounds.width >= 850,
          "Rich-text review uses a wider dialog"
        )
      assert(
        (await editor.boundingBox()).height >= 190,
        "Review editor provides room to write"
      )
      await dialog
        .getByRole("button", { name: "Add link", exact: true })
        .click()
      await expect(
        dialog.getByRole("textbox", { name: "Link URL" })
      ).toBeVisible()
      assert(
        await dialog.evaluate(
          (node) => node.scrollWidth <= node.clientWidth + 1
        ),
        "Link controls fit without horizontal scrolling"
      )
      await dialog
        .getByRole("button", { name: "Add link", exact: true })
        .click()
      await snapshot("review-reason-dialog")
      if (width >= 1280) {
        await page.setViewportSize({ width, height: 600 })
        const shortBounds = await dialog.boundingBox()
        assert(
          shortBounds.y >= 15 && shortBounds.y + shortBounds.height <= 585,
          "Reason dialog fits a short desktop viewport"
        )
        await dialog
          .getByRole("button", { name: "Send requested changes", exact: true })
          .scrollIntoViewIfNeeded()
        await expect(
          dialog.getByRole("button", { name: "Cancel", exact: true })
        ).toBeInViewport()
        await page.setViewportSize({ width, height: 1000 })
        checks += 2
      }
      checks += 4
      await dialog
        .getByRole("button", { name: "Send requested changes", exact: true })
        .click()
      await expect(dialog.getByRole("alert")).toContainText("Enter a reason")
      async function input(html) {
        await editor.evaluate((node, value) => {
          node.innerHTML = value
          node.dispatchEvent(new Event("input", { bubbles: true }))
        }, html)
      }
      await input("x".repeat(2001))
      assert(
        await editor.evaluate(
          (node) => node.scrollWidth <= node.clientWidth + 1
        ),
        "Long unbroken text wraps inside the reason editor"
      )
      assert(
        await dialog.evaluate(
          (node) => node.scrollWidth <= node.clientWidth + 1
        ),
        "Reason dialog has no horizontal overflow"
      )
      checks += 2
      await dialog
        .getByRole("button", { name: "Send requested changes", exact: true })
        .click()
      await expect(dialog.getByRole("alert")).toContainText("2,000")
      await input(
        "<p>Please correct your <strong>education details</strong>.</p>"
      )
      await dialog
        .getByRole("button", { name: "Send requested changes", exact: true })
        .click()
      await expect(dialog.getByRole("alert")).toContainText(
        "Review temporarily unavailable"
      )
      await expect(editor).toContainText("education details")
      await snapshot("retained-review-error")
      await dialog
        .getByRole("button", { name: "Send requested changes", exact: true })
        .click()
      await expect(dialog).toHaveCount(0)
      await expect(
        page.getByText(
          "Waiting for the applicant to update their information and resubmit."
        )
      ).toBeVisible()
      const history = page.getByRole("button", {
        name: "Membership history",
        exact: true,
      })
      await expect(history).toHaveAttribute("aria-expanded", "false")
      await expect(
        page.getByRole("button", { name: "Consent history", exact: true })
      ).toHaveCount(0)
      await history.click()
      await expect(history).toHaveAttribute("aria-expanded", "true")
      await history.click()
      checks += 2

      checks++
      await expect(
        page.getByRole("button", { name: "Verify Consent", exact: true })
      ).toHaveCount(0)
      await page
        .getByRole("link", { name: "View consent", exact: true })
        .click()
      await page.waitForURL(`**/volunteer-consents/${consent.id}`)
      checks++
      await expect(
        page.getByRole("button", {
          name: "View full applicant profile",
          exact: true,
        })
      ).toBeVisible({ timeout: 60000 })
      await expect(page.getByTitle("Consent form preview")).toBeVisible()
      // Wait for the native PDF plugin to receive the document page dimensions.
      await expect
        .poll(
          async () => {
            const frames = page
              .frames()
              .filter((frame) =>
                frame.url().startsWith("https://storage.vmis.test/consent.pdf")
              )
            for (const frame of frames) {
              const sizer = frame.locator("#sizer")
              if (
                (await sizer.count()) &&
                (await sizer.evaluate(
                  (node) => node.getBoundingClientRect().height > 0
                ))
              )
                return true
            }
            return false
          },
          { timeout: 15000 }
        )
        .toBe(true)
      checks++
      const documentBounds = await page
        .getByRole("region", { name: "Consent form", exact: true })
        .boundingBox()
      const detailsBounds = await page
        .getByRole("heading", { name: "Guardian information", exact: true })
        .boundingBox()
      const consentDetails = page.getByRole("region", {
        name: "Consent details",
        exact: true,
      })
      await expect(
        consentDetails.getByRole("heading", {
          name: member.applicant_name,
          exact: true,
        })
      ).toBeVisible()
      checks++
      if (width >= 1280) {
        assert(
          documentBounds.x + documentBounds.width <= detailsBounds.x,
          "Document is left of details"
        )
        const panelBounds = await consentDetails.boundingBox()
        assert(
          Math.abs(documentBounds.y - panelBounds.y) <= 1,
          "Form and details share a top edge"
        )
        checks++
      } else {
        assert(
          documentBounds.y < detailsBounds.y,
          "Document precedes details on mobile"
        )
      }
      assert(
        await consentDetails.evaluate(
          (node) => node.scrollHeight <= node.clientHeight + 1
        ),
        "Consent details grow with content instead of scrolling internally"
      )
      const collapsedHeight = (await consentDetails.boundingBox()).height
      const profileDisclosure = consentDetails.getByRole("button", {
        name: "View full applicant profile",
        exact: true,
      })
      await profileDisclosure.click()
      await expect(
        consentDetails.getByText("Date of birth", { exact: true })
      ).toBeVisible()
      await expect
        .poll(async () => (await consentDetails.boundingBox()).height)
        .toBeGreaterThan(collapsedHeight)
      const profilePanel = consentDetails
        .locator('[data-slot="accordion"]')
        .filter({
          has: page.getByRole("button", {
            name: "View full applicant profile",
            exact: true,
          }),
        })
      await expect
        .poll(() =>
          profilePanel.evaluate(
            (node) =>
              node
                .getAnimations({ subtree: true })
                .filter((animation) => animation.playState === "running").length
          )
        )
        .toBe(0)
      const lastProfileField = await consentDetails
        .getByText("Motivation", { exact: true })
        .boundingBox()
      const expandedProfileBounds = await profilePanel.boundingBox()
      assert(
        lastProfileField.y + lastProfileField.height <=
          expandedProfileBounds.y + expandedProfileBounds.height,
        "Expanded profile shows its final field without clipping"
      )
      await expect(
        consentDetails.getByText(member.applicant_name, { exact: true })
      ).toHaveCount(1)
      await expect(
        consentDetails.getByText(member.applicant_email, { exact: true })
      ).toHaveCount(1)
      await expect(
        consentDetails.getByText("Pending", { exact: true })
      ).toHaveCount(1)
      await snapshot("consent-profile-expanded")
      await profileDisclosure.click()
      await expect
        .poll(async () => (await consentDetails.boundingBox()).height)
        .toBeLessThanOrEqual(collapsedHeight + 1)
      checks += 6
      await expect(
        page.getByRole("img", {
          name: `${member.applicant_name}'s avatar`,
          exact: true,
        })
      ).toBeVisible()
      checks++
      await expect(page.getByRole("menu")).toHaveCount(0)
      checks += 2
      fs.writeFileSync(
        path.join(output, "synthetic-consent.pdf"),
        Buffer.from(pdf)
      )
      await snapshot("consent-applicant-review")
      await expect(
        page.getByRole("heading", {
          name: "Parent / Guardian Consent",
          exact: true,
        })
      ).toBeVisible()
      await expect(
        page.getByRole("heading", { name: "Membership decision", exact: true })
      ).toHaveCount(0)
      await expect(
        page.getByRole("heading", { name: "Applicant details", exact: true })
      ).toHaveCount(0)
      assert(
        (
          await page
            .getByRole("region", {
              name: "Parent / Guardian Consent",
              exact: true,
            })
            .boundingBox()
        ).width <= 1500
      )
      checks += 4
      await expect(
        page.getByRole("button", { name: "Accept membership", exact: true })
      ).toHaveCount(0)
      await page
        .getByRole("link", { name: "View membership", exact: true })
        .click()
      await page.waitForURL(`**/organization-memberships/${member.id}`)
      await expect(
        page.getByRole("heading", {
          name: "Review membership request",
          exact: true,
        })
      ).toBeVisible()
      await expect(
        page.getByRole("button", { name: "Verify Consent", exact: true })
      ).toHaveCount(0)
      await page
        .getByRole("link", { name: "View consent", exact: true })
        .click()
      await page.waitForURL(`**/volunteer-consents/${consent.id}`)
      await expect(
        page.getByRole("heading", {
          name: "Parent / Guardian Consent",
          exact: true,
        })
      ).toBeVisible()
      checks += 4
      await expect(
        page.getByRole("img", {
          name: `${member.applicant_name}'s avatar`,
          exact: true,
        })
      ).toBeVisible()
      await page.goto(`${web}/dashboard/volunteer-consents`, {
        waitUntil: "domcontentloaded",
      })
      await page
        .getByRole("link", {
          name: `Review ${member.applicant_name}`,
          exact: true,
        })
        .click()
      await page.waitForURL(`**/volunteer-consents/${consent.id}`)
      await expect(page.getByRole("menu")).toHaveCount(0)
      checks++
      await page
        .getByRole("button", { name: "Verify Consent", exact: true })
        .click()
      await page
        .getByRole("alertdialog")
        .getByRole("button", { name: "Verify Consent", exact: true })
        .click()
      await expect(page.getByRole("alertdialog")).toHaveCount(0)
      await expect(
        page.getByText("This consent review is read-only.", { exact: true })
      ).toBeVisible()
      checks++

      currentIdentity = {
        ...identity,
        id: id(2),
        username: "karma",
        email: "karma@example.test",
        permissions: ["profile.read", "profile.update", "files.upload"],
      }
      await page.goto(`${web}/dashboard/my-organizations`, {
        waitUntil: "domcontentloaded",
      })
      await expect(
        page.getByRole("cell", { name: "Changes requested", exact: true })
      ).toBeVisible()
      await page
        .getByRole("button", {
          name: `Actions for ${member.organization_name}`,
          exact: true,
        })
        .click()
      await page
        .getByRole("menuitem", { name: "View details", exact: true })
        .click()
      await expect(page).toHaveURL(
        new RegExp(`/my-organizations/memberships/${member.id}$`),
        { timeout: 60_000 }
      )
      await expect(page.getByRole("dialog")).toHaveCount(0)
      await page.reload({ waitUntil: "domcontentloaded" })
      const owner = page.getByRole("region", {
        name: "Membership details",
        exact: true,
      })
      await expect(
        owner.getByRole("heading", { name: "Request history", exact: true })
      ).toBeVisible()
      await expect(
        owner.getByRole("link", { name: "Update profile", exact: true })
      ).toBeVisible()
      await expect(
        owner.getByRole("link", { name: "Update consent", exact: true })
      ).toBeVisible()
      await snapshot("owner-corrections")
      checks++
      await owner
        .getByRole("button", { name: "Resubmit request", exact: true })
        .click()
      await page
        .getByRole("alertdialog")
        .getByRole("button", { name: "Resubmit request", exact: true })
        .click()
      await expect(
        owner.getByText("Awaiting approval", { exact: true })
      ).toBeVisible()
      currentIdentity = identity
      await page.goto(`${web}/dashboard/onboarding-settings`, {
        waitUntil: "domcontentloaded",
      })
      const destination = page.getByRole("combobox", {
        name: "Send membership and consent reviews to",
        exact: true,
      })
      await expect(destination).toBeVisible()
      await destination.click()
      await page
        .getByRole("option", { name: "Administrators", exact: true })
        .click()
      await page
        .getByRole("button", { name: "Save settings", exact: true })
        .click()
      await expect(
        page.getByRole("alert").filter({ hasText: "Settings changed" })
      ).toBeVisible()
      await expect(destination).toContainText("Administrators")
      await snapshot("settings-retained-conflict")
      await page
        .getByRole("button", { name: "Save settings", exact: true })
        .click()
      await expect(
        page.getByRole("button", { name: "Save settings", exact: true })
      ).toBeEnabled()
      assert.equal(policy.review_destination, "ADMIN")
      assert.equal(unexpected.length, 0, unexpected.join(", "))
      assert.equal(errors.length, 0, errors.join("\n"))
      assert.equal(
        writes.filter((w) => w.p.endsWith("/request-revision")).length,
        2
      )
      checks += 3
      await context.close()
    }
  } finally {
    await browser.close()
  }
  console.log(`${checks} membership review UI checks passed`)
}
main().catch((error) => {
  console.error(error)
  process.exitCode = 1
})
