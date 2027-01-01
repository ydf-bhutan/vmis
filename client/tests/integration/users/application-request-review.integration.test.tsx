import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { beforeEach, describe, expect, it, vi } from "vitest"
import {
  CoordinatorApplicationDetails,
  CoordinatorApplicationsPage,
} from "@/features/coordinators/pages/coordinator-applications-page"
import { OrganizationRequestDetails } from "@/features/organization-requests/pages/organization-requests-page"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn() }),
  useParams: () => ({}),
}))
const origin = "https://api.vmis.test/api/v1"
const date = "2026-11-01T06:00:00Z"
type Kind = "coordinator" | "organization"
const families = {
  coordinator: "coordinator-applications",
  organization: "organization-registration-requests",
}
const approvals = {
  coordinator: "Approve application",
  organization: "Approve organization / institution",
}
const history = [
  {
    id: "submitted",
    action: "SUBMITTED",
    actor_user_id: null,
    comment: null,
    created_at: date,
  },
]
let permissions: string[]
let applicantId: string
let linkedRequest: boolean
let failDecision: boolean
let status: string
let reason: string | null
let writes: { path: string; body: Record<string, unknown> }[]
let requestReads: number
let documentReads: number
let documentQueries: string[]
const paged = (data: unknown[]) => ({
  data,
  meta: {
    page: 1,
    page_size: 20,
    total_items: data.length,
    total_pages: 1,
    has_next: false,
    has_previous: false,
  },
})
function requestRecord() {
  return {
    id: "request",
    applicant_user_id: applicantId,
    people: { [applicantId]: "Pema Wangmo" },
    organization_name: "Community School",
    organization_type_id: "school",
    country_id: null,
    location_id: null,
    logo_file_id: null,
    email: "school@example.test",
    phone: "+97517123456",
    supporting_file_id: "document",
    status,
    submitted_at: date,
    reviewed_at: reason ? date : null,
    reviewed_by_user_id: null,
    review_comment: reason,
    actions: history,
    created_at: date,
    updated_at: date,
  }
}
function applicationRecord() {
  return {
    id: "application",
    applicant_user_id: applicantId,
    people: { [applicantId]: "Pema Wangmo" },
    application_type: "ORGANIZATION",
    organization_id: linkedRequest ? null : "organization",
    organization_registration_request_id: linkedRequest ? "request" : null,
    administrative_area_id: null,
    designation: "Teacher",
    experience: "Two years mentoring volunteers",
    reason: "Help volunteers in my community",
    supporting_file_id: "document",
    psea_certificate_file_id: "certificate",
    status,
    submitted_at: date,
    reviewed_at: reason ? date : null,
    reviewed_by_user_id: null,
    review_comment: reason,
    actions: history,
    created_at: date,
    updated_at: date,
  }
}
beforeEach(() => {
  setAccessToken("synthetic-access")
  permissions = [
    "users.read",
    "organizations.requests.read_all",
    "coordinators.applications.read_all",
    ...["organizations.requests", "coordinators.applications"].flatMap(
      (prefix) =>
        ["approve", "reject", "request_revision"].map(
          (action) => `${prefix}.${action}`
        )
    ),
  ]
  applicantId = "applicant"
  linkedRequest = failDecision = false
  status = "PENDING"
  reason = null
  requestReads = documentReads = 0
  documentQueries = []
  writes = []
  server.use(
    http.get(`${origin}/auth/me`, () =>
      HttpResponse.json({ data: { id: "reviewer", permissions } })
    ),
    http.get(`${origin}/users/:id`, () =>
      HttpResponse.json({
        data: {
          id: "applicant",
          full_name: "Pema Wangmo",
          email: "pema@example.test",
          username: "pema",
          status: "ACTIVE",
          roles: [],
        },
      })
    ),
    http.get(`${origin}/organization-types`, () =>
      HttpResponse.json({ data: [{ id: "school", name: "School" }] })
    ),
    http.get(`${origin}/locations/countries`, () =>
      HttpResponse.json(paged([]))
    ),
    http.get(`${origin}/onboarding/options`, () =>
      HttpResponse.json({ data: {} })
    ),
    http.get(`${origin}/public/qualifications`, () =>
      HttpResponse.json(paged([]))
    ),
    http.get(`${origin}/public/organizations/:id`, () =>
      HttpResponse.json({
        data: { id: "organization", name: "Community School" },
      })
    ),
    http.get(`${origin}/organizations/:id`, () =>
      HttpResponse.json({
        data: { id: "organization", name: "Community School" },
      })
    ),
    http.get(`${origin}/admin/organizations/options`, () =>
      HttpResponse.json(paged([{ id: "existing", name: "Existing School" }]))
    ),
    http.get(`${origin}/admin/organizations/:id`, () =>
      HttpResponse.json({
        data: { id: "organization", name: "Community School" },
      })
    ),
    http.get(`${origin}/admin/coordinator-applications/:id`, () =>
      HttpResponse.json({ data: applicationRecord() })
    ),
    http.get(`${origin}/admin/coordinator-applications`, () =>
      HttpResponse.json(paged([applicationRecord()]))
    ),
    http.get(`${origin}/admin/organization-registration-requests/:id`, () => {
      requestReads++
      return HttpResponse.json({ data: requestRecord() })
    }),
    http.get(`${origin}/:family/:id/supporting-document-url`, ({ request }) => {
      documentReads++
      documentQueries.push(new URL(request.url).search)
      return HttpResponse.json({
        data: { download_url: "https://storage.vmis.test/document.pdf" },
      })
    }),
    http.post(
      `${origin}/admin/:family/:id/:action`,
      async ({ request, params }) => {
        const body = (await request.json()) as Record<string, unknown>
        writes.push({ path: new URL(request.url).pathname, body })
        if (failDecision)
          return HttpResponse.json(
            { detail: "This review changed. Try again." },
            { status: 409 }
          )
        status =
          params.action === "approve"
            ? "APPROVED"
            : params.action === "reject"
              ? "REJECTED"
              : "REVISION_REQUIRED"
        reason = typeof body.comment === "string" ? body.comment : null
        return HttpResponse.json({
          data:
            params.family === families.coordinator
              ? applicationRecord()
              : requestRecord(),
        })
      }
    )
  )
})
function renderReview(kind: Kind) {
  return renderWithProviders(
    kind === "coordinator" ? (
      <CoordinatorApplicationDetails id="application" onClose={vi.fn()} />
    ) : (
      <OrganizationRequestDetails id="request" onClose={vi.fn()} />
    )
  )
}

describe.each<Kind>(["coordinator", "organization"])(
  "%s review layout and decisions",
  (kind) => {
    it("keeps supporting details and history collapsed without duplicating the summary", async () => {
      const user = userEvent.setup()
      renderReview(kind)
      expect(
        await screen.findByRole("button", { name: approvals[kind] })
      ).toBeVisible()
      expect(await screen.findByText("Pema Wangmo")).toBeVisible()
      expect(
        screen.getAllByText("Awaiting review", { exact: true })
      ).toHaveLength(1)
      const details = screen.getByRole("button", {
        name:
          kind === "coordinator"
            ? "Application details"
            : "Organization / Institution details",
      })
      expect(details).toHaveAttribute("aria-expanded", "false")
      const historyTrigger = screen.getByRole("button", {
        name: "Review history",
      })
      expect(historyTrigger).toHaveAttribute("aria-expanded", "false")
      expect(screen.queryByRole("list")).not.toBeInTheDocument()
      await user.click(details)
      expect(
        screen.getByText(
          kind === "coordinator" ? "Teacher" : "school@example.test"
        )
      ).toBeVisible()
      await user.click(historyTrigger)
      expect(screen.getByRole("list")).toBeVisible()
      if (kind === "organization") expect(documentReads).toBe(0)
    })

    it.each(["approve", "request-revision", "reject"])(
      "preserves the %s confirmation and required reason",
      async (action) => {
        const user = userEvent.setup()
        renderReview(kind)
        const approve = await screen.findByRole("button", {
          name: approvals[kind],
        })
        const label =
          action === "approve"
            ? approvals[kind]
            : action === "reject"
              ? "Reject"
              : "Request Changes"
        if (action === "approve") await user.click(approve)
        else {
          await user.click(
            screen.getByRole("button", { name: "Other actions" })
          )
          await user.click(await screen.findByRole("menuitem", { name: label }))
        }
        const dialog = screen.getByRole("alertdialog")
        expect(writes).toHaveLength(0)
        if (action !== "approve") {
          await user.click(within(dialog).getByRole("button", { name: label }))
          expect(within(dialog).getByRole("alert")).toHaveTextContent(
            "Enter a reason"
          )
          expect(writes).toHaveLength(0)
          await user.type(
            within(dialog).getByRole("textbox", { name: /Reason/ }),
            "Please update the supporting document."
          )
        }
        await user.click(within(dialog).getByRole("button", { name: label }))
        await waitFor(() =>
          expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument()
        )
        expect(writes).toHaveLength(1)
        expect(writes[0].path).toBe(
          `/api/v1/admin/${families[kind]}/${kind === "coordinator" ? "application" : "request"}/${action}`
        )
        if (action !== "approve")
          expect(writes[0].body.comment).toBe(
            "Please update the supporting document."
          )
        expect(
          screen.queryByRole("button", { name: "Other actions" })
        ).not.toBeInTheDocument()
      }
    )

    it("retains the reason after a failed decision", async () => {
      failDecision = true
      const user = userEvent.setup()
      renderReview(kind)
      await user.click(
        await screen.findByRole("button", { name: "Other actions" })
      )
      await user.click(
        await screen.findByRole("menuitem", { name: "Request Changes" })
      )
      const dialog = screen.getByRole("alertdialog")
      const input = within(dialog).getByRole("textbox", { name: /Reason/ })
      await user.type(input, "Correct the contact information.")
      await user.click(
        within(dialog).getByRole("button", { name: "Request Changes" })
      )
      expect(await within(dialog).findByRole("alert")).toHaveTextContent(
        "This review changed"
      )
      expect(input).toHaveValue("Correct the contact information.")
      failDecision = false
      await user.click(
        within(dialog).getByRole("button", { name: "Request Changes" })
      )
      await waitFor(() =>
        expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument()
      )
      expect(writes).toHaveLength(2)
      expect(writes[1]).toEqual(writes[0])
    })

    it("does not offer decisions to read-only reviewers", async () => {
      permissions = [
        "organizations.requests.read_all",
        "coordinators.applications.read_all",
      ]
      renderReview(kind)
      expect(
        await screen.findByText("This review record is read-only.")
      ).toBeVisible()
      expect(
        screen.queryByRole("button", { name: approvals[kind] })
      ).not.toBeInTheDocument()
      expect(
        screen.queryByRole("button", { name: "Other actions" })
      ).not.toBeInTheDocument()
      // The name comes with the record; opening the account is a separate right.
      expect(screen.getByText("Pema Wangmo")).toBeVisible()
      expect(
        screen.queryByRole("link", { name: /Pema Wangmo/ })
      ).not.toBeInTheDocument()
    })
    it("shows only granted secondary decisions when approval is unavailable", async () => {
      const prefix =
        kind === "coordinator"
          ? "coordinators.applications"
          : "organizations.requests"
      permissions = [`${prefix}.read_all`, `${prefix}.request_revision`]
      const user = userEvent.setup()
      renderReview(kind)
      await user.click(
        await screen.findByRole("button", { name: "Other actions" })
      )
      expect(
        screen.queryByRole("button", { name: approvals[kind] })
      ).not.toBeInTheDocument()
      expect(
        await screen.findByRole("menuitem", { name: "Request Changes" })
      ).toBeVisible()
      expect(
        screen.queryByRole("menuitem", { name: "Reject" })
      ).not.toBeInTheDocument()
    })
  }
)

describe("coordinator document previews", () => {
  it("previews both documents within the review page", async () => {
    const user = userEvent.setup()
    renderReview("coordinator")
    const first = await screen.findByTitle("Expression of interest preview")
    expect(first).toHaveAttribute("referrerpolicy", "no-referrer")
    expect(first).toHaveAttribute(
      "src",
      expect.stringContaining("storage.vmis.test")
    )
    await user.click(screen.getByRole("button", { name: "Select document" }))
    await user.click(
      await screen.findByRole("menuitem", { name: "PSEA certificate" })
    )
    expect(await screen.findByTitle("PSEA certificate preview")).toBeVisible()
    expect(documentReads).toBeGreaterThanOrEqual(2)
    expect(documentQueries).toContain("?preview=true")
    expect(documentQueries).toContain("?document_kind=psea&preview=true")
  })
})

it.each([2, 0, undefined])(
  "keeps PSEA approval on the certificate endpoint with version %s",
  async (version) => {
    status = "APPROVED"
    let certificateStatus = "PENDING"
    const record = () => ({
      ...applicationRecord(),
      psea_status: certificateStatus,
      psea_version: version,
    })
    const applicationUrl = `${origin}/admin/coordinator-applications/application`
    server.use(
      http.get(applicationUrl, () => HttpResponse.json({ data: record() })),
      http.post(
        `${applicationUrl}/psea-certificate/approve`,
        async ({ request }) => {
          const body = (await request.json()) as Record<string, unknown>
          writes.push({ path: new URL(request.url).pathname, body })
          certificateStatus = "APPROVED"
          return HttpResponse.json({ data: record() })
        }
      )
    )
    const user = userEvent.setup()
    renderReview("coordinator")
    const label = "Approve certificate"
    await user.click(await screen.findByRole("button", { name: label }))
    const dialog = screen.getByRole("alertdialog")
    await user.click(within(dialog).getByRole("button", { name: label }))

    if (!version) {
      expect(await within(dialog).findByRole("alert")).toHaveTextContent(
        "Refresh the application to load the current certificate"
      )
      expect(writes).toEqual([])
      return
    }

    await waitFor(() =>
      expect(
        screen.queryByRole("button", { name: label })
      ).not.toBeInTheDocument()
    )
    expect(writes).toEqual([
      {
        path: new URL(`${applicationUrl}/psea-certificate/approve`).pathname,
        body: { version },
      },
    ])
  }
)

it("shows useful coordinator list details without the application statement", async () => {
  renderWithProviders(<CoordinatorApplicationsPage />)
  const table = await screen.findByRole("table")
  expect(await within(table).findByText("Pema Wangmo")).toBeVisible()
  expect(await within(table).findByText("Community School")).toBeVisible()
  expect(within(table).getByText("Cluster Coordinator")).toBeVisible()
  expect(
    within(table).queryByText("Help volunteers in my community")
  ).not.toBeInTheDocument()
})

it("keeps coordinator self-review unavailable", async () => {
  applicantId = "reviewer"
  renderReview("coordinator")
  expect(
    await screen.findByText(
      "Another reviewer must review your own application."
    )
  ).toBeVisible()
  expect(
    screen.queryByRole("button", { name: "Approve application" })
  ).not.toBeInTheDocument()
  expect(
    screen.queryByRole("button", { name: "Other actions" })
  ).not.toBeInTheDocument()
})

it("opens a linked organization review and returns to the coordinator application", async () => {
  linkedRequest = true
  const user = userEvent.setup()
  renderReview("coordinator")
  await user.click(
    await screen.findByRole("button", {
      name: "View Organization / Institution request",
    })
  )
  expect(
    screen.getByRole("heading", {
      name: "Review organization / institution request",
    })
  ).toBeVisible()
  await user.click(screen.getByRole("button", { name: "Back" }))
  expect(
    screen.getByRole("heading", { name: "Review coordinator application" })
  ).toBeVisible()
  expect(requestReads).toBeGreaterThan(0)
})

it("does not fetch a linked request without organization-request read permission", async () => {
  permissions = permissions.filter(
    (code) => !code.startsWith("organizations.requests")
  )
  linkedRequest = true
  renderReview("coordinator")
  expect(
    await screen.findByText(
      "This application includes an organization / institution registration request."
    )
  ).toBeVisible()
  expect(
    screen.queryByRole("button", {
      name: "View Organization / Institution request",
    })
  ).not.toBeInTheDocument()
  expect(requestReads).toBe(0)
})

it("includes an explicitly selected existing organization only on approval", async () => {
  permissions.push("organizations.read")
  const user = userEvent.setup()
  renderReview("organization")
  await user.click(
    await screen.findByRole("button", {
      name: "Approve organization / institution",
    })
  )
  const dialog = screen.getByRole("alertdialog")
  await user.click(
    within(dialog).getByRole("combobox", { name: "Organization / Institution" })
  )
  await user.click(
    await screen.findByRole("option", { name: "Existing School" })
  )
  await user.click(
    within(dialog).getByRole("button", {
      name: "Approve organization / institution",
    })
  )
  await waitFor(() => expect(writes).toHaveLength(1))
  expect(writes[0].body.existing_organization_id).toBe("existing")
})
