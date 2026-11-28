// Requires the existing, explicitly isolated registration_validation_api helper.
// Never run against the configured application API. See features/management/README.md.
const assert = require("node:assert/strict")
const fs = require("node:fs")
const path = require("node:path")
const root = path.resolve(__dirname, "..")
const { chromium } = require(
  path.join(
    process.env.PLAYWRIGHT_NODE_MODULES ||
      path.resolve(root, "../server/tmp/registration-browser/node_modules"),
    "playwright"
  )
)
const backend = process.env.MANAGEMENT_TEST_API || "http://127.0.0.1:8032"
const frontend = process.env.MANAGEMENT_TEST_WEB || "http://localhost:3000"
const password = "management-browser-test-password-123"
const pdf = Buffer.from("%PDF-1.7\n1 0 obj <</Type /Catalog>> endobj\n%%EOF\n")
const results = [],
  errors = []
let prefix, info, admin
async function api(endpoint, token, method = "GET", body, expected = 200) {
  const response = await fetch(backend + "/api/v1" + endpoint, {
    method,
    headers: {
      Origin: frontend,
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(body === undefined ? {} : { "Content-Type": "application/json" }),
    },
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
  })
  const data = await response.json()
  assert.equal(
    response.status,
    expected,
    `${method} ${endpoint}: ${data.detail || response.status}`
  )
  return data.data
}
async function login(email) {
  return (await api("/auth/login", null, "POST", { email, password }))
    .access_token
}
async function createUser(label, volunteer = false) {
  const username = `${prefix}-${label}`
  const row = await api(
    "/auth/register",
    null,
    "POST",
    {
      username,
      email: `${username}@example.com`,
      password,
      first_name: label,
      last_name: "Management Tester",
    },
    201
  )
  const token = await login(`${username}@example.com`)
  if (volunteer) await api("/me/volunteer-registration", token, "POST")
  if (volunteer)
    await api("/me/profile", token, "PATCH", {
      first_name: label,
      last_name: "Management Tester",
      date_of_birth: "2000-01-01",
      phone: "+97517234567",
      location_id: info.district_id,
    })
  return { id: row.id, token, username }
}
async function upload(token, purpose) {
  const session = await api(
    "/files/uploads",
    token,
    "POST",
    {
      filename: "management-test.pdf",
      content_type: "application/pdf",
      size_bytes: pdf.length,
      purpose,
    },
    201
  )
  const target = new URL(session.upload_url)
  const put = await fetch(
    backend + "/__validation/storage" + target.pathname + target.search,
    { method: "PUT", headers: session.required_headers, body: pdf }
  )
  assert.equal(put.status, 200)
  return (
    await api(
      `/files/uploads/${session.upload_session_id}/complete`,
      token,
      "POST"
    )
  ).id
}
async function createConsent(user, organizationId) {
  await api(
    "/me/organization-memberships",
    user.token,
    "POST",
    { organization_id: organizationId, is_primary: true },
    201
  )
  const memberships = await api(
    "/coordinator/organization-memberships?status=PENDING&page_size=100",
    admin
  )
  const member = memberships.find((row) => row.user_id === user.id)
  await api(
    `/coordinator/organization-memberships/${member.id}/approve`,
    admin,
    "POST",
    { version: member.version }
  )
  const document = await upload(user.token, "GUARDIAN_CONSENT")
  return api(
    "/me/volunteer-consent",
    user.token,
    "POST",
    {
      guardian_name: `Guardian ${user.username}`,
      guardian_relationship: "Parent",
      guardian_phone: "+97517234567",
      document_file_id: document,
      organization_id: organizationId,
    },
    201
  )
}
async function main() {
  const apiUrl = new URL(backend)
  assert(
    ["localhost", "127.0.0.1"].includes(apiUrl.hostname),
    "Only a local validation API is permitted"
  )
  info = await (await fetch(backend + "/__validation/info")).json()
  assert(
    info.prefix.startsWith("registration-qa-"),
    "Expected isolated validation helper"
  )
  prefix = info.prefix
  admin = await login(`${prefix}-admin@example.com`)
  const applicant = await createUser("applicant")
  const cluster = await createUser("cluster")
  const district = await createUser("district")
  const proposalDocument = await upload(
    applicant.token,
    "ORGANIZATION_DOCUMENT"
  )
  async function proposal(label) {
    return api(
      "/organization-registration-requests",
      applicant.token,
      "POST",
      {
        organization_name: `${prefix} ${label}`,
        organization_type_id: info.organization_type_id,
        location_id: info.district_id,
        supporting_file_id: proposalDocument,
      },
      201
    )
  }
  const toApprove = await proposal("Approve School"),
    toRevise = await proposal("Revise School"),
    toReject = await proposal("Reject School"),
    stale = await proposal("Stale School")
  const clusterApp = await api(
    "/coordinator-applications",
    cluster.token,
    "POST",
    {
      application_type: "ORGANIZATION",
      organization_id: info.organization_id,
      reason: `${cluster.username}: Support Volunteers in the management validation school.`,
    },
    201
  )
  const areaApp = await api(
    "/coordinator-applications",
    district.token,
    "POST",
    {
      application_type: "ADMINISTRATIVE_AREA",
      administrative_area_id: info.district_id,
      reason: `${district.username}: Support regional Volunteers for validation.`,
    },
    201
  )
  const browser = await chromium.launch({
    executablePath:
      process.env.CHROME_PATH ||
      "C:/Program Files/Google/Chrome/Application/chrome.exe",
    headless: true,
  })
  async function session(user) {
    const context = await browser.newContext({
      viewport: { width: 1280, height: 900 },
    })
    context.setDefaultTimeout(20000)
    const page = await context.newPage()
    page.on("pageerror", (error) => errors.push(error.message))
    await context.route("https://storage.test/**", (route) =>
      route.fulfill({ body: pdf, contentType: "application/pdf" })
    )
    await context.route("**/api/v1/**", async (route) => {
      const url = new URL(route.request().url())
      if (url.pathname === "/api/v1/auth/refresh")
        return route.fulfill({
          contentType: "application/json",
          body: JSON.stringify({
            success: true,
            data: {
              access_token: user.token,
              token_type: "bearer",
              expires_in: 900,
            },
          }),
        })
      const headers = {
        ...route.request().headers(),
        Authorization: `Bearer ${user.token}`,
        Origin: frontend,
      }
      delete headers.host
      const response = await route.fetch({
        url: backend + url.pathname + url.search,
        headers,
      })
      await route.fulfill({ response })
    })
    return { context, page }
  }
  async function pageAt(s, route) {
    console.log(`Live browser: ${route}`)
    await s.page.goto(`${frontend}/dashboard/${route}`)
  }
  async function findProposal(s, name) {
    await pageAt(s, "organization-requests")
    await s.page
      .getByRole("textbox", { name: "Search requests", exact: true })
      .fill(name)
    await s.page.getByRole("button", { name, exact: true }).waitFor()
    await s.page.getByRole("button", { name, exact: true }).click()
  }
  async function review(s, label, reason) {
    await s.page
      .getByRole("button", { name: label, exact: true })
      .last()
      .click()
    const dialog = s.page.getByRole("alertdialog")
    if (reason) await dialog.getByRole("textbox").fill(reason)
    await dialog.getByRole("button", { name: label, exact: true }).click()
    await dialog.waitFor({ state: "hidden" })
  }
  try {
    const s = await session({ token: admin })
    await findProposal(s, toApprove.organization_name)
    const popup = s.context.waitForEvent("page")
    await s.page
      .getByRole("button", { name: "View Document", exact: true })
      .click()
    const document = await popup
    await document.waitForURL(/storage\.test/)
    await document.close()
    await review(s, "Approve")
    const approved = await api(
      `/admin/organization-registration-requests/${toApprove.id}`,
      admin
    )
    assert.equal(approved.status, "APPROVED")
    assert(approved.approved_organization_id)
    await pageAt(s, "organizations")
    await s.page
      .getByRole("textbox", { name: "Search organizations", exact: true })
      .fill(toApprove.organization_name)
    await s.page
      .getByRole("button", { name: toApprove.organization_name, exact: true })
      .waitFor()
    results.push(
      "A: organization document and approval creates a visible organization"
    )
    await findProposal(s, toRevise.organization_name)
    await review(s, "Request Changes", "Update the registration information.")
    await api(
      `/me/organization-registration-requests/${toRevise.id}`,
      applicant.token,
      "PATCH",
      { address_text: "Updated address" }
    )
    await api(
      `/me/organization-registration-requests/${toRevise.id}/resubmit`,
      applicant.token,
      "POST"
    )
    assert.equal(
      (
        await api(
          `/admin/organization-registration-requests/${toRevise.id}`,
          admin
        )
      ).status,
      "PENDING"
    )
    results.push("B: organization revision and applicant resubmission")
    await findProposal(s, toReject.organization_name)
    await review(
      s,
      "Reject",
      "The institution cannot be accepted for this validation."
    )
    assert.equal(
      (
        await api(
          `/admin/organization-registration-requests/${toReject.id}`,
          admin
        )
      ).status,
      "REJECTED"
    )
    results.push("C: organization rejection retains history")
    for (const [application, user, label] of [
      [clusterApp, cluster, "D"],
      [areaApp, district, "E"],
    ]) {
      await pageAt(s, "coordinator-applications")
      const filtered = s.page.waitForResponse((response) => {
        const url = new URL(response.url())
        return (
          url.pathname.endsWith("/admin/coordinator-applications") &&
          url.searchParams.get("search") === user.username
        )
      })
      await s.page
        .getByRole("textbox", {
          name: "Search application reasons",
          exact: true,
        })
        .fill(user.username)
      await filtered
      await s.page
        .getByRole("row")
        .filter({ hasText: user.username })
        .getByRole("button", { name: "Review application", exact: true })
        .click()
      if (label === "E")
        await s.page
          .getByText(/Bhutan.*Thimphu/, { exact: false })
          .first()
          .waitFor()
      await review(s, "Approve")
      assert.equal(
        (await api(`/admin/coordinator-applications/${application.id}`, admin))
          .status,
        "APPROVED"
      )
      const assignments = await api(`/admin/coordinators/${user.id}`, admin)
      assert.equal(
        label === "D"
          ? assignments.organization_assignments.length
          : assignments.administrative_area_assignments.length,
        1
      )
      results.push(
        `${label}: ${label === "D" ? "Cluster" : "Dzongkhag"} approval creates its assignment`
      )
    }
    const revisionApplicant = await createUser("revision-coordinator")
    const revisionApp = await api(
      "/coordinator-applications",
      revisionApplicant.token,
      "POST",
      {
        application_type: "ORGANIZATION",
        organization_id: approved.approved_organization_id,
        reason: `${revisionApplicant.username}: Review my revised application.`,
      },
      201
    )
    await pageAt(s, "coordinator-applications")
    await s.page
      .getByRole("textbox", { name: "Search application reasons", exact: true })
      .fill(revisionApplicant.username)
    await s.page
      .getByRole("row")
      .filter({ hasText: revisionApplicant.username })
      .getByRole("button", { name: "Review application", exact: true })
      .click()
    await review(
      s,
      "Request Changes",
      "Explain previous volunteering experience."
    )
    await api(
      `/me/coordinator-applications/${revisionApp.id}`,
      revisionApplicant.token,
      "PATCH",
      { experience: "Two years of volunteering." }
    )
    await api(
      `/me/coordinator-applications/${revisionApp.id}/resubmit`,
      revisionApplicant.token,
      "POST"
    )
    const revisedApp = await api(
      `/admin/coordinator-applications/${revisionApp.id}`,
      admin
    )
    assert.equal(revisedApp.status, "PENDING")
    assert(
      revisedApp.actions.some(
        (action) => action.action === "REVISION_REQUESTED"
      )
    )
    results.push(
      "F: coordinator revision retains history and returns to Pending"
    )
    const firstVolunteer = await createUser("scoped-volunteer", true),
      secondVolunteer = await createUser("revision-volunteer", true),
      otherVolunteer = await createUser("other-volunteer", true)
    const firstConsent = await createConsent(
        firstVolunteer,
        info.organization_id
      ),
      secondConsent = await createConsent(
        secondVolunteer,
        info.organization_id
      ),
      otherConsent = await createConsent(
        otherVolunteer,
        approved.approved_organization_id
      )
    const c = await session(cluster)
    async function consentFor(user) {
      await pageAt(c, "volunteer-consents")
      const filtered = c.page.waitForResponse((response) => {
        const url = new URL(response.url())
        return (
          url.pathname.endsWith("/coordinator/volunteer-consents") &&
          url.searchParams.get("volunteer_search") === user.username
        )
      })
      await c.page
        .getByRole("textbox", { name: "Search Volunteers", exact: true })
        .fill(user.username)
      await filtered
      await c.page.waitForFunction(
        () => document.querySelectorAll("table tbody tr").length === 1
      )
      await c.page
        .getByRole("button", { name: "Review volunteer consent", exact: true })
        .click()
    }
    await consentFor(firstVolunteer)
    const consentPopup = c.context.waitForEvent("page")
    await c.page
      .getByRole("button", {
        name: "View Signed Consent Document",
        exact: true,
      })
      .click()
    const signed = await consentPopup
    await signed.waitForURL(/storage\.test/)
    await signed.close()
    await review(c, "Verify Consent")
    assert.equal(
      (
        await api(
          `/coordinator/volunteer-consents/${firstConsent.id}`,
          cluster.token
        )
      ).status,
      "VERIFIED"
    )
    results.push(
      "G: Cluster Coordinator views the authorized document and verifies consent"
    )
    await consentFor(secondVolunteer)
    await review(c, "Request Changes", "Provide a complete guardian signature.")
    await api("/me/volunteer-consent/resubmit", secondVolunteer.token, "POST")
    await consentFor(secondVolunteer)
    await review(c, "Verify Consent")
    assert.equal(
      (
        await api(
          `/coordinator/volunteer-consents/${secondConsent.id}`,
          cluster.token
        )
      ).status,
      "VERIFIED"
    )
    results.push("H: consent revision, resubmission and verification")
    await api(
      `/coordinator/volunteer-consents/${otherConsent.id}`,
      cluster.token,
      "GET",
      undefined,
      403
    )
    const allowed = await api(
      "/coordinator/volunteer-consents?page_size=100",
      cluster.token
    )
    assert(!allowed.some((row) => row.id === otherConsent.id))
    results.push(
      "I: another organization's consent is absent and direct access returns 403"
    )
    await findProposal(s, stale.organization_name)
    await api(
      `/admin/organization-registration-requests/${stale.id}/approve`,
      admin,
      "POST",
      {}
    )
    await s.page.getByRole("button", { name: "Approve", exact: true }).click()
    await s.page
      .getByRole("alertdialog")
      .getByRole("button", { name: "Approve", exact: true })
      .click()
    await s.page.getByText("This review record is read-only.").waitFor()
    results.push(
      "J: a stale browser approval refreshes the already processed record"
    )
    assert.deepEqual(errors, [])
    const output = path.resolve(root, "../server/tmp/management-browser")
    fs.mkdirSync(output, { recursive: true })
    fs.writeFileSync(
      path.join(output, "live-results.json"),
      JSON.stringify(
        {
          results,
          errors,
          backend:
            "Real FastAPI and disposable PostgreSQL; injected object storage; bearer session supplied by test harness",
        },
        null,
        2
      )
    )
    console.log(
      `Live management: ${results.length} scenarios passed, no page errors.`
    )
    await c.context.close()
    await s.context.close()
  } finally {
    await browser.close()
  }
}
main().catch((error) => {
  console.error(error.message)
  process.exitCode = 1
})
