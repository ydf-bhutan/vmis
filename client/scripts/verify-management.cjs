// Uses the existing TypeScript compiler, Node assertions, and optional local Playwright.
// node scripts/verify-management.cjs [--browser]
const assert = require("node:assert/strict")
const fs = require("node:fs")
const path = require("node:path")
const ts = require("typescript")
const root = path.resolve(__dirname, "..")
const cache = new Map(),
  requests = [],
  invalidations = []
let accountId = "account-a"
class ApiError extends Error {
  constructor(message, status) {
    super(message)
    this.status = status
  }
}
const mocks = {
  "@/features/users/hooks/use-current-user": {
    useCurrentUser: () => ({ data: accountId ? { id: accountId } : undefined }),
  },
  "@/lib/api/http": {
    ApiError,
    apiRequest: async (url, options = {}) => {
      requests.push({ url, options })
      return { data: {}, meta: {} }
    },
  },
  "@/lib/api/authenticated-request": {
    authenticatedApiRequest: async (url, options = {}) => {
      requests.push({ url, options })
      return { data: {}, meta: {} }
    },
  },
  "@tanstack/react-query": {
    useQuery: (options) => options,
    useMutation: (options) => options,
    useQueryClient: () => ({
      invalidateQueries: async ({ queryKey }) => invalidations.push(queryKey),
    }),
  },
  sonner: { toast: { success() {}, error() {} } },
}
function load(relative) {
  const filename = path.resolve(root, relative)
  if (cache.has(filename)) return cache.get(filename)
  const loaded = { exports: {} }
  cache.set(filename, loaded.exports)
  const source = ts.transpileModule(fs.readFileSync(filename, "utf8"), {
    compilerOptions: {
      module: ts.ModuleKind.CommonJS,
      target: ts.ScriptTarget.ES2022,
    },
  }).outputText
  function resolve(name) {
    if (mocks[name]) return mocks[name]
    if (name.startsWith("@/")) return load(name.slice(2) + ".ts")
    if (name.startsWith("."))
      return load(
        path.relative(root, path.resolve(path.dirname(filename), name)) + ".ts"
      )
    return require(name)
  }
  new Function("require", "module", "exports", source)(
    resolve,
    loaded,
    loaded.exports
  )
  return loaded.exports
}
let checks = 0
function check(run) {
  run()
  checks++
}
async function contracts() {
  const utils = load("features/management/lib/workflow.ts"),
    schema = load(
      "features/organizations/schemas/organization-schema.ts"
    ).organizationSchema
  check(() => assert(!utils.reviewCommentSchema.safeParse("   ").success))
  check(() =>
    assert.equal(
      utils.reviewCommentSchema.parse("  Missing signature  "),
      "Missing signature"
    )
  )
  check(() =>
    assert(!utils.reviewCommentSchema.safeParse("x".repeat(2001)).success)
  )
  for (const status of [
    "APPROVED",
    "VERIFIED",
    "REJECTED",
    "REVISION_REQUIRED",
    "CANCELLED",
  ])
    check(() => assert.equal(utils.canReview(status), false))
  check(() => assert.equal(utils.canReview("PENDING"), true))
  check(() =>
    assert.equal(utils.workflowLabel("ORGANIZATION"), "Cluster Coordinator")
  )
  check(() =>
    assert.equal(
      utils.workflowLabel("ADMINISTRATIVE_AREA"),
      "Dzongkhag Coordinator"
    )
  )
  check(() =>
    assert.equal(utils.workflowLabel("REVISION_REQUIRED"), "Changes Requested")
  )
  check(() =>
    assert.match(
      utils.managementError(new ApiError("Scope denied", 403)),
      /Scope denied/
    )
  )
  check(() =>
    assert.match(
      utils.managementError(new ApiError("Already processed", 409)),
      /Already processed/
    )
  )
  for (const url of [
    "javascript:alert(1)",
    "data:text/html,bad",
    "https://user:secret@storage.test/file",
    "http://storage.test/file",
  ])
    check(() => assert.throws(() => utils.validateDownloadUrl(url)))
  check(() =>
    assert.equal(
      utils.validateDownloadUrl(
        "https://storage.test/file?signature=temporary"
      ),
      "https://storage.test/file?signature=temporary"
    )
  )
  const input = {
    name: " Example School ",
    organization_type_id: "00000000-0000-4000-8000-000000000001",
    registration_number: null,
    email: null,
    phone: null,
    location_id: null,
    address_text: null,
    latitude: null,
    longitude: null,
  }
  check(() => assert.equal(schema.parse(input).name, "Example School"))
  for (const patch of [
    { name: " " },
    { organization_type_id: "bad" },
    { email: "invalid" },
    { latitude: 91 },
    { longitude: -181 },
  ])
    check(() => assert(!schema.safeParse({ ...input, ...patch }).success))
  const access = load(
    "features/permissions/lib/authorization.ts"
  ).hasPermissions
  check(() =>
    assert(
      access(
        ["volunteers.consents.read_scoped"],
        ["volunteers.consents.read_all", "volunteers.consents.read_scoped"],
        "any"
      )
    )
  )
  check(() =>
    assert(!access(["volunteers.consents.read_scoped"], "organizations.read"))
  )
  const org = load("features/organizations/api/organizations-api.ts")
  await org.getOrganizations({
    page: 2,
    page_size: 20,
    search: "A & B",
    status: "ARCHIVED",
  })
  check(() => {
    const url = new URL(requests.at(-1).url, "https://api.test")
    assert.equal(url.searchParams.get("page"), "2")
    assert.equal(url.searchParams.get("search"), "A & B")
    assert.equal(url.searchParams.get("status"), "ARCHIVED")
  })
  await org.saveOrganization({ input: schema.parse(input) })
  check(() => {
    assert.equal(requests.at(-1).options.method, "POST")
    assert.equal(JSON.parse(requests.at(-1).options.body).status, undefined)
  })
  await org.saveOrganization({ id: "school", input: schema.parse(input) })
  check(() => assert.equal(requests.at(-1).options.method, "PATCH"))
  for (const action of ["activate", "suspend", "archive"]) {
    await org.changeOrganizationStatus({ id: "school", action })
    check(() =>
      assert.equal(
        requests.at(-1).url,
        `/api/v1/admin/organizations/school/${action}`
      )
    )
  }
  const proposals = load(
    "features/organization-requests/api/organization-requests-api.ts"
  )
  await proposals.reviewOrganizationRequest({
    id: "request",
    action: "approve",
    existing_organization_id: "existing",
  })
  check(() =>
    assert.equal(
      JSON.parse(requests.at(-1).options.body).existing_organization_id,
      "existing"
    )
  )
  const coordinators = load("features/coordinators/api/coordinators-api.ts")
  for (const action of ["approve", "request-revision", "reject"]) {
    await coordinators.reviewApplication({
      id: "application",
      action,
      comment: "reason",
    })
    check(() =>
      assert.equal(
        requests.at(-1).url,
        `/api/v1/admin/coordinator-applications/application/${action}`
      )
    )
  }
  for (const area of [true, false]) {
    await coordinators.endAssignment({ id: "assignment", area })
    check(() =>
      assert.equal(
        requests.at(-1).url,
        `/api/v1/admin/${area ? "administrative-area" : "organization"}-coordinator-assignments/assignment/deactivate`
      )
    )
    await coordinators.assignCoordinator({
      userId: "user",
      targetId: "target",
      area,
      primary: true,
    })
    check(() =>
      assert.equal(
        requests.at(-1).url,
        `/api/v1/admin/${area ? "administrative-areas" : "organizations"}/target/coordinators/user/assign`
      )
    )
  }
  const consent = load(
    "features/volunteer-consents/api/volunteer-consents-api.ts"
  )
  for (const mode of ["admin", "coordinator"]) {
    await consent.getConsents(mode, {
      status: "PENDING",
      volunteer_search: "Pema",
      page: 3,
      page_size: 20,
    })
    check(() => {
      assert(
        requests.at(-1).url.startsWith(`/api/v1/${mode}/volunteer-consents?`)
      )
      assert(requests.at(-1).url.includes("volunteer_search=Pema"))
    })
    for (const action of ["verify", "request-revision", "reject"]) {
      await consent.reviewConsent({
        mode,
        id: "consent",
        action,
        comment: "reason",
      })
      check(() =>
        assert.equal(
          requests.at(-1).url,
          `/api/v1/${mode}/volunteer-consents/consent/${action}`
        )
      )
    }
  }
  const membership = load(
    "features/organization-memberships/api/memberships-api.ts"
  )
  await membership.reviewMembership({
    id: "member",
    action: "approve",
    version: 1,
  })
  check(() =>
    assert.deepEqual(JSON.parse(requests.at(-1).options.body), { version: 1 })
  )
  await membership.reviewMembership({
    id: "member",
    action: "reject",
    comment: "reason",
    version: 2,
  })
  check(() =>
    assert.equal(JSON.parse(requests.at(-1).options.body).comment, "reason")
  )
  const mutation = load(
    "features/organization-requests/hooks/use-organization-requests.ts"
  ).useReviewOrganizationRequest()
  await mutation.onSuccess()
  check(() => assert(invalidations.some((key) => key[1] === "organizations")))
  check(() =>
    assert(invalidations.some((key) => key[1] === "organization-requests"))
  )
  invalidations.length = 0
  await mutation.onError(new ApiError("Already processed", 409))
  check(() => assert(invalidations.length > 0))
  check(() => assert(invalidations.every((key) => key.length >= 2)))
  invalidations.length = 0
  await mutation.onError(new ApiError("Forbidden", 403))
  check(() => assert(invalidations.length > 0))
  invalidations.length = 0
  await mutation.onError(new ApiError("Invalid reason", 422))
  check(() => assert.equal(invalidations.length, 0))
  const consentHooks = load(
    "features/volunteer-consents/hooks/use-volunteer-consents.ts"
  )
  const firstAccount = consentHooks.useConsents("coordinator", { page: 1 })
  accountId = "account-b"
  const secondAccount = consentHooks.useConsents("coordinator", { page: 1 })
  check(() =>
    assert.notDeepEqual(firstAccount.queryKey, secondAccount.queryKey)
  )
  check(() =>
    assert.equal(secondAccount.retry(0, new ApiError("Forbidden", 403)), false)
  )
  accountId = null
  check(() =>
    assert.equal(
      consentHooks.useConsents("coordinator", { page: 1 }).enabled,
      false
    )
  )
  accountId = "account-a"
  console.log(`Management contracts: ${checks} assertions passed.`)
}

async function browserChecks() {
  const installed =
    process.env.PLAYWRIGHT_NODE_MODULES ||
    path.resolve(root, "../server/tmp/registration-browser/node_modules")
  const { chromium, expect } = process.env.PLAYWRIGHT_NODE_MODULES
    ? require(path.join(installed, "playwright"))
    : require("@playwright/test")
  const browser = await chromium.launch({
    executablePath:
      process.env.CHROME_PATH ||
      "C:/Program Files/Google/Chrome/Application/chrome.exe",
    headless: true,
  })
  const web = process.env.MANAGEMENT_TEST_WEB || "http://127.0.0.1:3000"
  const output = path.resolve(root, "../server/tmp/management-browser")
  fs.mkdirSync(output, { recursive: true })
  const permissions = [
    "users.read",
    "organizations.read",
    "organizations.create",
    "organizations.update",
    "organizations.activate",
    "organizations.suspend",
    "organizations.archive",
    "organizations.types.manage",
    "organizations.requests.read_all",
    "organizations.requests.approve",
    "organizations.requests.reject",
    "organizations.requests.request_revision",
    "coordinators.applications.read_all",
    "coordinators.applications.approve",
    "coordinators.applications.reject",
    "coordinators.applications.request_revision",
    "coordinators.assignments.read",
    "coordinators.assignments.manage",
    "volunteers.read_all",
    "volunteers.consents.read_all",
    "volunteers.consents.admin_override",
    "volunteers.consents.verify",
    "volunteers.consents.reject",
    "volunteers.consents.request_revision",
    "organizations.memberships.read_scoped",
    "organizations.memberships.manage",
    "organizations.memberships.review",
  ]
  const uid = (n) => `00000000-0000-4000-8000-${String(n).padStart(12, "0")}`
  const timestamp = "2026-10-07T06:00:00Z"
  const meta = { id: uid(1), created_at: timestamp, updated_at: timestamp }
  const org = {
    ...meta,
    id: uid(2),
    name: "Example School",
    organization_type_id: uid(3),
    registration_number: "REG-01",
    email: "school@example.test",
    phone: "+97517234567",
    address_text: "School road",
    location_id: uid(4),
    latitude: null,
    longitude: null,
    status: "ACTIVE",
    approved_at: timestamp,
    approved_by_user_id: uid(1),
    created_by_user_id: uid(1),
    archived_at: null,
  }
  const area = {
    id: uid(4),
    country_id: uid(5),
    location_type_id: uid(6),
    parent_id: null,
    name: "Thimphu",
    code: "THI",
    is_active: true,
  }
  const country = {
    id: uid(5),
    name: "Bhutan",
    iso2: "BT",
    is_active: true,
    structured_locations_enabled: true,
  }
  const action = {
    id: uid(7),
    action: "SUBMITTED",
    actor_user_id: uid(1),
    comment: null,
    created_at: timestamp,
  }
  const proposal = {
    ...meta,
    id: uid(8),
    applicant_user_id: uid(1),
    organization_name: "Requested School",
    organization_type_id: uid(3),
    location_id: uid(4),
    registration_number: null,
    address_text: "Request road",
    email: null,
    phone: null,
    supporting_file_id: uid(9),
    status: "PENDING",
    submitted_at: timestamp,
    reviewed_at: null,
    reviewed_by_user_id: null,
    review_comment: null,
    approved_organization_id: null,
    actions: [action],
  }
  const application = {
    ...meta,
    id: uid(10),
    applicant_user_id: uid(1),
    application_type: "ORGANIZATION",
    organization_id: uid(2),
    administrative_area_id: null,
    organization_registration_request_id: null,
    designation: "Teacher",
    reason: "Support local volunteers",
    experience: "Two years",
    supporting_file_id: uid(9),
    psea_certificate_file_id: uid(9),
    status: "PENDING",
    submitted_at: timestamp,
    reviewed_at: null,
    reviewed_by_user_id: null,
    review_comment: null,
    actions: [action],
  }
  const consent = {
    ...meta,
    id: uid(11),
    volunteer_user_id: uid(1),
    organization_id: uid(2),
    guardian_name: "Karma Dema",
    guardian_relationship: "Parent",
    guardian_phone: "+97517234567",
    guardian_email: null,
    document_file_id: uid(9),
    status: "PENDING",
    submitted_at: timestamp,
    reviewed_at: null,
    reviewed_by_user_id: null,
    review_comment: null,
    actions: [action],
  }
  const assignment = {
    ...meta,
    id: uid(12),
    user_id: uid(1),
    organization_id: uid(2),
    administrative_area_id: null,
    started_at: timestamp,
    ended_at: null,
    is_primary: true,
    is_active: true,
    assigned_by_user_id: uid(1),
    source_application_id: uid(10),
    source: "APPLICATION",
  }
  const member = {
    ...meta,
    id: uid(13),
    user_id: uid(1),
    organization_id: uid(2),
    status: "PENDING",
    membership_type: "VOLUNTEER",
    is_primary: true,
    joined_at: null,
    left_at: null,
    approved_by_user_id: null,
    applicant_name: "Pema Dorji",
    applicant_email: "pema@example.test",
    organization_name: "Example School",
    version: 1,
  }
  const volunteer = {
    user_id: uid(1),
    username: "pema",
    first_name: "Pema",
    last_name: "Wangchuk",
    account_status: "ACTIVE",
    profile: {
      phone: "+97517234567",
      location_id: uid(4),
      address_text: "Thimphu",
      qualification: "Student",
    },
    volunteering: {
      skills: ["Teaching"],
      interests: ["Community"],
      volunteer_term: "1 Year",
    },
    eligibility: {
      organization_membership_status: "ACTIVE",
      consent_status: "PENDING",
      eligible_for_participation: false,
      blocking_reasons: ["CONSENT_PENDING"],
    },
  }
  const envelope = (data) => ({ success: true, message: null, data })
  const results = [],
    errors = []
  async function session(grants = permissions, options = {}) {
    const context = await browser.newContext({
      viewport: { width: options.width || 1280, height: 900 },
    })
    context.setDefaultTimeout(15000)
    const calls = [],
      state = {
        proposal: structuredClone(proposal),
        application: structuredClone(application),
        consent: structuredClone(consent),
        assignment: structuredClone(assignment),
        org: structuredClone(org),
        member: structuredClone(member),
        conflict: false,
        forbidden: false,
        empty: false,
        failList: false,
        totalItems: null,
        membershipEnabled: options.membershipEnabled !== false,
      }
    const page = await context.newPage()
    page.setDefaultNavigationTimeout(60000)
    page.on("pageerror", (error) => errors.push(error.message))
    await context.route("https://storage.test/**", (route) =>
      route.fulfill({ body: "test document", contentType: "application/pdf" })
    )
    await context.route("**/api/v1/**", async (route) => {
      const request = route.request(),
        url = new URL(request.url()),
        p = url.pathname,
        method = request.method()
      calls.push({
        path: p,
        query: url.searchParams.toString(),
        method,
        body: request.postDataJSON(),
      })
      const respond = (data, status = 200) =>
        route.fulfill({
          status,
          contentType: "application/json",
          body: JSON.stringify(
            status === 200 ? envelope(data) : { detail: data }
          ),
        })
      const list = (rows) =>
        route.fulfill({
          contentType: "application/json",
          body: JSON.stringify({
            ...envelope(state.empty ? [] : rows),
            meta: {
              page: Number(url.searchParams.get("page") || 1),
              page_size: 20,
              total_items: state.empty ? 0 : (state.totalItems ?? rows.length),
              total_pages: state.totalItems
                ? Math.ceil(state.totalItems / 20)
                : 1,
              has_next: Boolean(
                state.totalItems &&
                Number(url.searchParams.get("page") || 1) <
                  Math.ceil(state.totalItems / 20)
              ),
              has_previous: false,
            },
          }),
        })
      if (p.endsWith("/auth/refresh"))
        return respond({
          access_token: "test-access-token",
          token_type: "bearer",
        })
      if (p.endsWith("/auth/me"))
        return respond({
          id: options.reviewerId || uid(1),
          username: "reviewer",
          email: "reviewer@example.test",
          status: "ACTIVE",
          permissions: grants,
        })
      if (p.endsWith("/roles")) return list([])
      if (p.endsWith("/me/notifications/unread-count"))
        return respond({ count: 0 })
      if (p.endsWith("/me/notifications"))
        return route.fulfill({
          json: {
            data: [],
            meta: { next_cursor: null, has_more: false, limit: 20 },
          },
        })
      if (p.endsWith("/me/notifications/stream"))
        return route.fulfill({
          contentType: "text/event-stream",
          body: ": synthetic heartbeat\n\n",
        })
      if (p.endsWith("/onboarding/options"))
        return respond({
          membership_requires_verification: state.membershipEnabled,
        })
      if (p.endsWith("/organization-types"))
        return p.includes("/admin/")
          ? list([
              { id: uid(3), name: "School", code: "SCHOOL", is_active: true },
            ])
          : respond([{ id: uid(3), name: "School" }])
      if (p.endsWith("/locations/countries")) return list([country])
      if (p.endsWith("/types") && p.includes("/locations/"))
        return respond([{ id: uid(6), code: "DZONGKHAG", name: "Dzongkhag" }])
      if (p.endsWith("/locations/roots")) return list([area])
      if (p.endsWith("/locations/areas")) return list([area])
      if (p.endsWith("/public/qualifications")) return list([])
      if (p.endsWith("/public/volunteer-terms")) return list([])
      if (p.endsWith("/path")) return respond({ country, locations: [area] })
      if (p.endsWith("/locations/search")) return respond([area])
      if (p.includes("document-url"))
        return respond({
          download_url:
            "https://storage.test/temporary.pdf?signature=temporary",
          expires_at: timestamp,
        })
      if (p === "/api/v1/users")
        return list([
          {
            id: uid(1),
            full_name: "Pema Wangchuk",
            email: "pema@example.test",
            status: "ACTIVE",
          },
        ])
      if (p.startsWith("/api/v1/users/"))
        return respond({
          id: uid(1),
          full_name: "Pema Wangchuk",
          email: "pema@example.test",
          status: "ACTIVE",
          roles: [],
        })
      if (/\/coordinators\/.+\/assign$/.test(p))
        return respond(state.assignment)
      if (p.endsWith("/deactivate")) {
        state.assignment.is_active = false
        state.assignment.ended_at = timestamp
        return respond(state.assignment)
      }
      if (/\/organizations\/.+\/coordinators$/.test(p))
        return list([state.assignment])
      if (/\/coordinators\/.+$/.test(p))
        return respond({
          user: { id: uid(1), username: "pema", email: "pema@example.test" },
          roles: ["CLUSTER_COORDINATOR"],
          organization_assignments: [state.assignment],
          administrative_area_assignments: [],
        })
      if (p.endsWith("/coordinators"))
        return list([
          { id: uid(1), username: "pema", email: "pema@example.test" },
        ])
      const domain = p.includes("organization-registration-requests")
        ? "proposal"
        : p.includes("coordinator-applications")
          ? "application"
          : p.includes("volunteer-consents")
            ? "consent"
            : p.includes("organization-memberships")
              ? "member"
              : p.includes("/organizations")
                ? "org"
                : null
      if (domain) {
        const row = state[domain],
          last = p.split("/").at(-1)
        if (state.forbidden) return respond("Outside authorized scope", 403)
        if (method === "POST" || method === "PATCH") {
          if (state.conflict) {
            state.conflict = false
            row.status = domain === "consent" ? "VERIFIED" : "APPROVED"
            return respond("This record has already been processed.", 409)
          }
          const transitions = {
            approve: domain === "member" ? "ACTIVE" : "APPROVED",
            verify: "VERIFIED",
            reject: domain === "member" ? "INACTIVE" : "REJECTED",
            "request-revision": "REVISION_REQUIRED",
            activate: "ACTIVE",
            suspend: "SUSPENDED",
            archive: "ARCHIVED",
          }
          if (transitions[last]) {
            row.status = transitions[last]
            row.review_comment = request.postDataJSON()?.comment || null
            row.actions?.push({
              ...action,
              id: uid(20 + calls.length),
              action: row.status,
              comment: row.review_comment,
            })
          } else Object.assign(row, request.postDataJSON())
          return respond(row)
        }
        if (last === row.id) return respond(row)
        if (state.failList) return respond("Temporary API failure", 500)
        const matches =
          !url.searchParams.get("status") ||
          url.searchParams.get("status") === row.status
        return list(
          matches
            ? [
                domain === "consent"
                  ? {
                      id: row.id,
                      created_at: row.created_at,
                      updated_at: row.updated_at,
                      volunteer_user_id: row.volunteer_user_id,
                      organization_id: row.organization_id,
                      status: row.status,
                      submitted_at: row.submitted_at,
                      reviewed_at: row.reviewed_at,
                    }
                  : row,
              ]
            : []
        )
      }
      if (p.includes("/volunteers/")) return respond(volunteer)
      if (p.endsWith("/volunteers")) return list([volunteer])
      throw new Error(`Unhandled fixture endpoint: ${method} ${p}`)
    })
    return { page, context, calls, state }
  }
  async function go(session, route, title) {
    console.log(`Browser checking: ${route}`)
    await session.page.goto(`${web}/dashboard/${route}`, {
      timeout: 60000,
      waitUntil: "domcontentloaded",
    })
    await session.page
      .getByRole("heading", { name: title, exact: true })
      .waitFor()
  }
  async function openReview(s, label) {
    await s.page
      .getByRole("button", { name: label, exact: true })
      .first()
      .click()
  }
  async function actionReview(s, actionName, confirmName, comment) {
    await s.page
      .getByRole("button", { name: actionName, exact: true })
      .last()
      .click()
    const dialog = s.page.getByRole("alertdialog")
    if (comment !== undefined) await dialog.getByRole("textbox").fill(comment)
    await dialog.getByRole("button", { name: confirmName, exact: true }).click()
    return dialog
  }
  try {
    if (process.env.MANAGEMENT_REVIEW_ONLY === "1") {
      let checks = 0
      for (const width of [320, 768, 1440]) {
        for (const kind of ["organization", "coordinator"]) {
          const s = await session(permissions, { width, reviewerId: uid(99) })
          const coordinator = kind === "coordinator"
          const row = coordinator ? s.state.application : s.state.proposal
          const route = coordinator
            ? "coordinator-applications"
            : "organization-requests"
          const title = coordinator
            ? "Review coordinator application"
            : "Review organization request"
          const approval = coordinator
            ? "Approve application"
            : "Approve organization"
          await s.page.goto(`${web}/dashboard/${route}/${row.id}`, {
            waitUntil: "domcontentloaded",
          })
          const region = s.page.getByRole("region", {
            name: title,
            exact: true,
          })
          await expect(
            region.getByRole("button", { name: approval, exact: true })
          ).toBeVisible({ timeout: 60000 })
          await expect(
            region.getByText("Pema Wangchuk", { exact: true })
          ).toBeVisible()
          await expect(
            region.getByText("Pending", { exact: true })
          ).toHaveCount(1)
          assert(
            (await region.boundingBox()).width <= 900,
            "Review uses the narrow catalog layout"
          )
          const details = region.getByRole("button", {
            name: coordinator ? "Application details" : "Organization details",
            exact: true,
          })
          const history = region.getByRole("button", {
            name: "Review history",
            exact: true,
          })
          await expect(details).toHaveAttribute("aria-expanded", "false")
          await expect(history).toHaveAttribute("aria-expanded", "false")
          assert.equal(
            s.calls.filter((call) => call.path.includes("document-url")).length,
            0
          )
          assert(
            await s.page.evaluate(
              () => document.documentElement.scrollWidth <= innerWidth + 1
            ),
            `Review fits ${width}px`
          )
          await s.page.screenshot({
            path: path.join(output, `${kind}-review-${width}.png`),
            fullPage: true,
          })
          await details.click()
          await expect(
            region.getByText(
              coordinator ? "Two years" : "Registration number",
              { exact: true }
            )
          ).toBeVisible()
          assert(
            await region
              .locator("dl")
              .evaluate(
                (node) => getComputedStyle(node).borderTopWidth === "0px"
              ),
            "Expanded fields do not add nested borders"
          )
          await details.click()
          await history.click()
          await expect(region.getByRole("list")).toBeVisible()
          await history.click()
          const menu = region.getByRole("button", {
            name: "Other actions",
            exact: true,
          })
          await menu.focus()
          await menu.press("Enter")
          await expect(
            s.page.getByRole("menuitem", { name: "Reject", exact: true })
          ).toBeVisible()
          await s.page
            .getByRole("menuitem", { name: "Request Changes", exact: true })
            .press("Enter")
          const dialog = s.page.getByRole("alertdialog")
          await expect(dialog).toBeVisible()
          const bounds = await dialog.boundingBox()
          assert(
            bounds.width <= width - 31 && bounds.x >= 15,
            "Decision dialog fits the screen"
          )
          if (width >= 1280)
            assert(bounds.width >= 850, "Reason dialog has room to write")
          await dialog
            .getByRole("button", { name: "Request Changes", exact: true })
            .click()
          await expect(dialog.getByRole("alert")).toContainText(
            "Enter a reason"
          )
          await dialog
            .getByRole("textbox", { name: /Reason/ })
            .fill("Please update your supporting document.")
          assert(
            await dialog.evaluate(
              (node) => node.scrollWidth <= node.clientWidth + 1
            ),
            "Decision dialog has no horizontal overflow"
          )
          await s.page.screenshot({
            path: path.join(output, `${kind}-reason-${width}.png`),
            fullPage: true,
          })
          await dialog
            .getByRole("button", { name: "Request Changes", exact: true })
            .click()
          await expect(dialog).toHaveCount(0)
          await expect(
            region.getByText("Waiting for the applicant to resubmit.", {
              exact: true,
            })
          ).toBeVisible()
          assert(
            s.calls.some(
              (call) =>
                call.method === "POST" &&
                call.path.endsWith("/request-revision")
            ),
            "Decision uses the domain endpoint"
          )
          assert(
            !s.calls.some((call) => call.path.includes("/assign")),
            "Coordinator review does not add a separate assignment request"
          )
          checks += 16
          await s.context.close()
        }
      }
      const linked = await session(permissions, { reviewerId: uid(99) })
      linked.state.application.organization_id = null
      linked.state.application.organization_registration_request_id =
        linked.state.proposal.id
      await linked.page.goto(
        `${web}/dashboard/coordinator-applications/${linked.state.application.id}`
      )
      await linked.page
        .getByRole("button", { name: "View organization request", exact: true })
        .click()
      await expect(
        linked.page.getByRole("heading", {
          name: "Review organization request",
          exact: true,
        })
      ).toBeVisible()
      await linked.page
        .getByRole("button", { name: "Back", exact: true })
        .click()
      await expect(
        linked.page.getByRole("heading", {
          name: "Review coordinator application",
          exact: true,
        })
      ).toBeVisible()
      checks += 2
      await linked.context.close()
      const self = await session()
      await self.page.goto(
        `${web}/dashboard/coordinator-applications/${self.state.application.id}`
      )
      await expect(
        self.page.getByText(
          "Another reviewer must review your own application.",
          { exact: true }
        )
      ).toBeVisible()
      await expect(
        self.page.getByRole("button", {
          name: "Approve application",
          exact: true,
        })
      ).toHaveCount(0)
      checks += 2
      await self.context.close()
      assert.deepEqual(errors, [])
      console.log(
        `${checks} coordinator and organization review browser checks passed; synthetic API fixtures only.`
      )
      return
    }
    if (process.env.MANAGEMENT_VISUAL_ONLY === "1") {
      const routes = [
        ["organizations", "Organization / Institution Management"],
        ["organization-requests", "Organization Registration Requests"],
        ["coordinator-applications", "Coordinator Applications"],
        ["coordinators", "Coordinators"],
        ["volunteers", "Volunteers"],
        ["volunteer-consents", "Consent Verification"],
        ["organization-memberships", "Membership Requests"],
      ]
      for (const width of [360, 768, 1440]) {
        for (const [route, title] of routes) {
          const s = await session(permissions, { width })
          await go(s, route, title)
          const main = s.page.locator("main")
          await (
            width < 768
              ? main.locator("article").first()
              : main.getByRole("table").first()
          ).waitFor()
          assert(
            await s.page.evaluate(
              () => document.documentElement.scrollWidth <= innerWidth
            ),
            `${route} overflows at ${width}px`
          )
          assert.equal(
            await main.getByRole("table").count(),
            width < 768 ? 0 : 1
          )
          await s.page.screenshot({
            path: path.join(output, `${route}-redesign-${width}.png`),
            fullPage: true,
          })
          if (route === "organizations" && width === 1440) {
            const controls = await Promise.all([
              main
                .getByRole("textbox", {
                  name: "Search organizations",
                  exact: true,
                })
                .boundingBox(),
              main
                .getByRole("button", { name: "Status", exact: true })
                .boundingBox(),
              main
                .getByRole("button", {
                  name: "Organization type",
                  exact: true,
                })
                .boundingBox(),
            ])
            assert(
              controls.every(
                (control) =>
                  control &&
                  Math.abs(control.height - controls[0].height) < 2 &&
                  Math.abs(control.y - controls[0].y) < 2
              ),
              "Toolbar search and filter buttons must have equal heights and vertical alignment"
            )
            await main
              .getByRole("button", { name: "Status", exact: true })
              .click()
            await s.page
              .getByRole("menuitemradio", { name: "Active", exact: true })
              .click()
            await main.getByText("1 filter applied", { exact: true }).waitFor()
            await main
              .getByRole("button", { name: "Clear filters", exact: true })
              .click()
            assert.equal(
              await main
                .getByRole("button", { name: "Clear filters", exact: true })
                .count(),
              0
            )
            await main
              .getByRole("button", { name: "Status", exact: true })
              .waitFor()
          }
          if (route === "organizations") {
            const typeFilter = main.getByRole("button", {
              name: "Organization type",
              exact: true,
            })
            await typeFilter.focus()
            await typeFilter.press("Enter")
            await s.page
              .getByRole("menuitemradio", { name: "All types", exact: true })
              .waitFor()
            assert(
              await s.page.evaluate(
                () => document.documentElement.scrollWidth <= innerWidth
              ),
              `Filter menu overflows at ${width}px`
            )
            await s.page.keyboard.press("Escape")
          }
          const toggle = main.getByRole("button", {
            name: "Filters",
            exact: true,
          })
          if (await toggle.count()) {
            assert.equal(await toggle.getAttribute("aria-expanded"), "false")
            await toggle.focus()
            await toggle.press("Enter")
            assert.equal(await toggle.getAttribute("aria-expanded"), "true")
            assert(
              await s.page.evaluate(
                () => document.documentElement.scrollWidth <= innerWidth
              ),
              `${route} advanced filters overflow at ${width}px`
            )
            if (route === "organizations") {
              await main
                .getByRole("combobox", { name: "Country", exact: true })
                .waitFor()
              await s.page.screenshot({
                path: path.join(output, `${route}-filters-${width}.png`),
                fullPage: true,
              })
            }
          }
          await s.context.unrouteAll({ behavior: "ignoreErrors" })
          await s.context.close()
          results.push(
            `${route}: responsive layout and keyboard filters at ${width}px`
          )
        }
      }
      assert.deepEqual(errors, [])
      fs.writeFileSync(
        path.join(output, "redesign-results.json"),
        JSON.stringify(
          { results, errors, api: "Controlled fixtures; no database changes" },
          null,
          2
        )
      )
      console.log(
        `Management redesign: ${results.length} page/viewport checks passed, with no page errors.`
      )
      return
    }
    const orgSession = await session()
    await go(
      orgSession,
      "organizations",
      "Organization / Institution Management"
    )
    await openReview(orgSession, "Example School")
    await orgSession.page
      .getByText("Bhutan / Thimphu", { exact: true })
      .waitFor()
    await actionReview(orgSession, "Suspend", "Confirm")
    await orgSession.page
      .getByText("Suspended", { exact: true })
      .first()
      .waitFor()
    assert(orgSession.calls.some((call) => call.path.endsWith("/suspend")))
    results.push("Organization detail location and lifecycle confirmation")
    await orgSession.context.close()
    const form = await session()
    await go(form, "organizations", "Organization / Institution Management")
    await form.page
      .getByRole("button", { name: "Add Organization", exact: true })
      .click()
    await form.page
      .getByRole("button", { name: "Save Organization", exact: true })
      .click()
    await form.page
      .getByText("Enter an organization name.", { exact: true })
      .waitFor()
    assert.equal(
      form.calls.filter(
        (call) =>
          call.method === "POST" && call.path === "/api/v1/admin/organizations"
      ).length,
      0
    )
    await form.page
      .getByRole("textbox", { name: "Organization name *", exact: true })
      .fill("New School")
    await form.page
      .getByRole("region", { name: "Add Organization", exact: true })
      .getByRole("combobox", { name: "Organization type", exact: true })
      .click()
    await form.page.getByRole("option", { name: "School", exact: true }).click()
    await form.page
      .getByRole("button", { name: "Save Organization", exact: true })
      .click()
    await form.page
      .getByRole("button", { name: "New School", exact: true })
      .waitFor()
    await openReview(form, "New School")
    await form.page.getByRole("button", { name: "Edit", exact: true }).click()
    try {
      await form.page
        .getByRole("textbox", { name: "Phone", exact: true })
        .fill("+97517888888", { timeout: 45000 })
    } catch (error) {
      console.error("Organization edit diagnostic", {
        url: form.page.url(),
        content: await form.page.locator("main").innerText(),
        errors,
      })
      throw error
    }
    await form.page
      .getByRole("button", { name: "Save Organization", exact: true })
      .click()
    await form.page
      .getByRole("heading", {
        name: "Organization / Institution Management",
        exact: true,
      })
      .waitFor()
    assert.equal(form.state.org.phone, "+97517888888")
    await openReview(form, "New School")
    await actionReview(form, "Archive", "Confirm")
    await form.page.getByText("Archived", { exact: true }).first().waitFor()
    assert.equal(
      await form.page
        .getByRole("button", { name: "Activate", exact: true })
        .count(),
      0
    )
    results.push(
      "Organization creation validation, creation, editing and archive lifecycle"
    )
    await form.context.close()
    const pagination = await session()
    pagination.state.totalItems = 21
    await go(
      pagination,
      "organization-requests",
      "Organization Registration Requests"
    )
    await pagination.page
      .getByRole("button", { name: "Go to next page", exact: true })
      .click()
    await pagination.page.getByText("Page 2 of 2", { exact: true }).waitFor()
    await pagination.page
      .getByRole("textbox", { name: "Search requests", exact: true })
      .fill("School")
    await pagination.page.waitForResponse((response) => {
      const url = new URL(response.url())
      return (
        url.searchParams.get("search") === "School" &&
        url.searchParams.get("page") === "1"
      )
    })
    results.push("Server pagination and page reset after debounced search")
    await pagination.context.close()
    const empty = await session()
    empty.state.empty = true
    await go(
      empty,
      "organization-requests",
      "Organization Registration Requests"
    )
    await empty.page
      .getByText("No organization requests match the selected filters.")
      .waitFor()
    results.push("Empty state and clear filters")
    await empty.context.close()
    const failure = await session()
    failure.state.failList = true
    await go(
      failure,
      "organization-requests",
      "Organization Registration Requests"
    )
    await failure.page
      .getByText("Temporary API failure", { exact: true })
      .waitFor()
    failure.state.failList = false
    await failure.page
      .getByRole("button", { name: "Retry", exact: true })
      .click()
    await failure.page
      .getByRole("button", { name: "Requested School", exact: true })
      .waitFor()
    results.push("Backend error state and successful retry")
    await failure.context.close()
    for (const transition of ["approve", "request-revision", "reject"]) {
      const s = await session()
      await go(s, "organization-requests", "Organization Registration Requests")
      await openReview(s, "Requested School")
      assert.equal(
        s.calls.filter((call) => call.path.includes("document-url")).length,
        0
      )
      if (transition === "approve") {
        const popup = s.context.waitForEvent("page")
        await s.page
          .getByRole("button", { name: "View Document", exact: true })
          .click()
        const document = await popup
        await document.waitForURL(/storage\.test/)
        assert.equal(await document.evaluate(() => window.opener), null)
        await document.close()
      }
      const label =
        transition === "approve"
          ? "Approve"
          : transition === "reject"
            ? "Reject"
            : "Request Changes"
      await s.page.getByRole("button", { name: label, exact: true }).click()
      const dialog = s.page.getByRole("alertdialog")
      if (transition !== "approve") {
        await dialog.getByRole("button", { name: label, exact: true }).click()
        await dialog.getByText("Enter a reason.", { exact: true }).waitFor()
        assert.equal(
          s.calls.filter(
            (call) =>
              call.method === "POST" && call.path.endsWith(`/${transition}`)
          ).length,
          0
        )
        await dialog
          .getByRole("textbox")
          .fill("Please provide a signed registration letter.")
      }
      await dialog.getByRole("button", { name: label, exact: true }).click()
      await dialog.waitFor({ state: "hidden" })
      assert(s.calls.some((call) => call.path.endsWith(`/${transition}`)))
      if (transition === "request-revision")
        await s.page
          .getByText("Waiting for the applicant to resubmit.")
          .waitFor()
      results.push(
        `Organization request ${transition}, history, required reason and secure document handling`
      )
      await s.context.close()
    }
    for (const type of ["ORGANIZATION", "ADMINISTRATIVE_AREA"]) {
      const s = await session()
      s.state.application.application_type = type
      if (type === "ADMINISTRATIVE_AREA") {
        s.state.application.organization_id = null
        s.state.application.administrative_area_id = uid(4)
      }
      await go(s, "coordinator-applications", "Coordinator Applications")
      await openReview(s, "Review application")
      await s.page
        .getByText(
          type === "ORGANIZATION" ? "Example School" : "Bhutan / Thimphu",
          { exact: true }
        )
        .waitFor()
      await actionReview(s, "Approve", "Approve")
      await s.page.getByRole("alertdialog").waitFor({ state: "hidden" })
      assert.equal(
        s.calls.filter(
          (call) => call.method === "POST" && call.path.includes("/assign")
        ).length,
        0
      )
      results.push(
        `${type} coordinator approval uses a single transaction endpoint`
      )
      await s.context.close()
    }
    const scoped = [
      "volunteers.read_scoped",
      "volunteers.consents.read_scoped",
      "volunteers.consents.verify",
      "volunteers.consents.reject",
      "volunteers.consents.request_revision",
      "organizations.memberships.read_scoped",
      "organizations.memberships.review",
    ]
    for (const transition of ["verify", "request-revision", "reject"]) {
      const s = await session(scoped, { width: 360 })
      await go(s, "volunteer-consents", "Consent Verification")
      await openReview(s, "Review volunteer consent")
      await s.page.getByText("Karma Dema", { exact: true }).waitFor()
      assert(
        s.calls.some((call) =>
          call.path.startsWith("/api/v1/coordinator/volunteer-consents")
        )
      )
      assert.equal(
        s.calls.filter((call) =>
          call.path.startsWith("/api/v1/admin/volunteer-consents")
        ).length,
        0
      )
      const label =
        transition === "verify"
          ? "Verify Consent"
          : transition === "reject"
            ? "Reject"
            : "Request Changes"
      await actionReview(
        s,
        label,
        label,
        transition === "verify" ? undefined : "Missing guardian signature."
      )
      await s.page.getByRole("alertdialog").waitFor({ state: "hidden" })
      assert.equal(
        await s.page.evaluate(
          () => document.documentElement.scrollWidth > window.innerWidth
        ),
        false
      )
      if (transition === "verify")
        await s.page.screenshot({ path: path.join(output, "consent-360.png") })
      results.push(`Scoped consent ${transition} and 360px layout`)
      await s.context.close()
    }
    const stale = await session()
    await go(stale, "coordinator-applications", "Coordinator Applications")
    await openReview(stale, "Review application")
    stale.state.conflict = true
    await actionReview(stale, "Approve", "Approve")
    await stale.page
      .getByText("This record has already been processed.", { exact: true })
      .first()
      .waitFor()
    if (await stale.page.getByRole("alertdialog").count())
      await stale.page
        .getByRole("alertdialog")
        .getByRole("button", { name: "Cancel" })
        .click()
    await stale.page.getByText("This review record is read-only.").waitFor()
    results.push(
      "409 conflict refreshes detail and removes stale review actions"
    )
    await stale.context.close()
    const denied = await session(scoped)
    await go(denied, "volunteer-consents", "Consent Verification")
    await openReview(denied, "Review volunteer consent")
    await denied.page
      .getByRole("button", { name: "Verify Consent", exact: true })
      .waitFor()
    denied.state.forbidden = true
    await actionReview(denied, "Verify Consent", "Verify Consent")
    await denied.page
      .getByText(/no longer have access/)
      .first()
      .waitFor()
    results.push(
      "403 scope loss stays on the review page with a forbidden message"
    )
    await denied.context.close()
    const hidden = await session(scoped)
    await hidden.page.goto(`${web}/dashboard/organizations`)
    await hidden.page
      .getByRole("heading", { name: "You don't have access to this page" })
      .waitFor()
    assert.equal(
      hidden.calls.filter((call) => call.path === "/api/v1/admin/organizations")
        .length,
      0
    )
    assert.equal(
      await hidden.page
        .getByRole("link", { name: "Coordinator Applications", exact: true })
        .count(),
      0
    )
    results.push(
      "Permission-gated route does not fetch administrative management data"
    )
    await hidden.context.close()
    const coordinators = await session()
    await go(coordinators, "coordinators", "Coordinators")
    await openReview(coordinators, "View assignments")
    await actionReview(coordinators, "End Assignment", "End Assignment")
    await coordinators.page.getByText("Ended", { exact: true }).waitFor()
    assert.equal(
      await coordinators.page
        .getByRole("button", { name: "End Assignment", exact: true })
        .count(),
      0
    )
    results.push("Assignment deactivation preserves historical details")
    await coordinators.context.close()
    // Approval/revision/rejection and evidence are covered by verify-membership-review.cjs.
    const membership = await session(scoped)
    await go(membership, "organization-memberships", "Membership Requests")
    const requestLink = membership.page.getByRole("link", {
      name: "Pema Dorji",
      exact: true,
    })
    await requestLink.waitFor()
    assert.equal(
      await requestLink.getAttribute("href"),
      `/dashboard/organization-memberships/${uid(13)}`
    )
    results.push("Membership queue links to request-specific review")
    await membership.context.close()
    const disabled = await session(scoped, { membershipEnabled: false })
    await go(disabled, "organization-memberships", "Membership Requests")
    await disabled.page
      .getByRole("link", { name: "Pema Dorji", exact: true })
      .waitFor()
    assert(
      disabled.calls.some(
        (call) => call.path === "/api/v1/coordinator/organization-memberships"
      )
    )
    assert.equal(
      await disabled.page
        .locator('[data-slot="sidebar-menu-button"]')
        .filter({ hasText: "Membership Requests" })
        .count(),
      1
    )
    results.push(
      "Existing membership review/history remains available when new affiliations autoactivate"
    )
    await disabled.context.close()
    const volunteers = await session(scoped)
    await go(volunteers, "volunteers", "Volunteers")
    await volunteers.page
      .getByRole("button", { name: "Actions for pema" })
      .click()
    await volunteers.page
      .getByRole("menuitem", { name: "View Profile" })
      .click()
    await volunteers.page.getByRole("button", { name: "View Consent" }).click()
    await volunteers.page
      .getByRole("heading", { name: "Consent Verification", exact: true })
      .waitFor()
    results.push("Scoped Volunteer profile and consent navigation")
    await volunteers.context.close()
    for (const width of [360, 768, 1440]) {
      const s = await session(permissions, { width })
      await go(s, "organizations", "Organization / Institution Management")
      await s.page
        .getByRole("button", { name: "Example School", exact: true })
        .waitFor()
      assert.equal(
        await s.page.evaluate(
          () => document.documentElement.scrollWidth > window.innerWidth
        ),
        false
      )
      await s.page.screenshot({
        path: path.join(output, `organizations-${width}.png`),
      })
      results.push(`Organization table layout ${width}px`)
      await s.context.close()
    }
    assert.deepEqual(errors, [])
    fs.writeFileSync(
      path.join(output, "results.json"),
      JSON.stringify(
        {
          results,
          errors,
          api: "Controlled browser fixtures; no real database changes",
        },
        null,
        2
      )
    )
    console.log(
      `Management browser: ${results.length} scenarios passed; no page errors. API responses were controlled fixtures.`
    )
  } finally {
    await browser.close()
  }
}
contracts()
  .then(() =>
    process.argv.includes("--browser") ? browserChecks() : undefined
  )
  .catch((error) => {
    console.error(error)
    process.exitCode = 1
  })
