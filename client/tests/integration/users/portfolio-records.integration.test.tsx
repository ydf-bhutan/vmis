import { act, screen, waitFor, within } from "@testing-library/react"
import type { EvidenceRecord } from "@/features/portfolio-records/api"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { PortfolioSubmissionPage } from "@/features/portfolio-records/pages/submission-page"
import { PortfolioRecordDetailPage } from "@/features/portfolio-records/pages/record-detail-page"
import { PortfolioRecordsPage } from "@/features/portfolio-records/pages/records-page"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"

const navigation = vi.hoisted(() => ({ push: vi.fn() }))
vi.mock("next/navigation", () => ({ useRouter: () => navigation }))
const origin = "https://api.vmis.test/api/v1"
const owner = {
  id: "owner",
  username: "pema",
  full_name: "Pema Dorji",
  email: "pema@example.com",
  status: "ACTIVE",
  permissions: [
    "profile.read",
    "profile.update",
    "files.upload",
    "portfolio_records.manage_own",
    "portfolio_records.read_all",
    "portfolio_records.review_all",
  ],
}
const record = {
  id: "record",
  user_id: "other",
  kind: "ACHIEVEMENT",
  skill_id: null,
  skill_name: null,
  category_id: "11111111-1111-4111-8111-111111111111",
  category_name: "Leadership",
  title: "Youth leadership award",
  description: "Led a community team",
  issuer: "Community Academy",
  achieved_on: "2025-01-01",
  document_file_id: "file",
  document_name: "award.pdf",
  status: "REVISION_REQUIRED",
  version: 2,
  submitted_at: "2026-01-01T00:00:00Z",
  reviewed_at: "2026-01-02T00:00:00Z",
  review_comment: "Add the awarding body",
  review_comment_html: null,
  applicant_name: "Pema Dorji",
  applicant_email: "pema@example.com",
  applicant_avatar_file_id: "avatar",
  can_review: false,
  actions: [],
}
beforeEach(() => {
  vi.clearAllMocks()
  setAccessToken("synthetic-token")
  server.use(
    http.get(`${origin}/auth/me`, () => HttpResponse.json({ data: owner })),
    http.get(`${origin}/me/portfolio-records/policy`, () =>
      HttpResponse.json({
        data: {
          policies: ["SKILL", "ACHIEVEMENT"].map((kind) => ({
            kind,
            verification_required: true,
            review_destination: "COORDINATOR",
            version: 1,
            updated_at: "2026-01-01T00:00:00Z",
          })),
        },
      })
    ),
    http.get(`${origin}/me/portfolio-records/options/categories`, () =>
      HttpResponse.json({
        data: [
          {
            id: record.category_id,
            name: "Leadership",
            description: "Leadership recognition",
            entry_limit: 3,
            used: 1,
            is_active: true,
          },
        ],
      })
    ),
    http.get(`${origin}/me/portfolio-records/record`, () =>
      HttpResponse.json({ data: record })
    ),
    http.get(`${origin}/portfolio-records/record`, () =>
      HttpResponse.json({
        data: { ...record, status: "PENDING", can_review: true },
      })
    ),
    http.get(`${origin}/portfolio-records/record/document-url`, () =>
      HttpResponse.json({
        data: { download_url: "https://storage.example.test/award.pdf" },
      })
    )
  )
})
describe("evidence-backed skills and achievements", () => {
  it("loads applicant avatars in the review table without underlined links", async () => {
    let avatarReads = 0
    server.use(
      http.get(`${origin}/portfolio-records`, () =>
        HttpResponse.json({
          data: [{ ...record, kind: "SKILL", status: "PENDING" }],
          meta: { page: 1, page_size: 20, total_items: 1, total_pages: 1 },
        })
      ),
      http.get(`${origin}/portfolio-records/record/avatar-url`, () => {
        avatarReads++
        return HttpResponse.json({
          data: {
            file_id: "avatar",
            download_url: "https://storage.vmis.test/avatar.png",
            expires_at: new Date(Date.now() + 600_000).toISOString(),
          },
        })
      })
    )
    renderWithProviders(<PortfolioRecordsPage staff />)
    expect(await screen.findAllByText("Pema Dorji")).not.toHaveLength(0)
    await waitFor(() => expect(avatarReads).toBe(1))
    const applicantLink = screen
      .getAllByRole("link")
      .find((link) => link.textContent?.includes("Pema Dorji"))
    expect(applicantLink).toHaveClass("hover:no-underline")
  })
  it("submits a catalog-selected skill with a completed private evidence upload", async () => {
    let submitted: Record<string, unknown> | undefined
    const skillId = "22222222-2222-4222-8222-222222222222"
    server.use(
      http.get(`${origin}/lookups/skills`, () =>
        HttpResponse.json({
          data: [{ id: skillId, name: "First aid" }],
          meta: {
            page: 1,
            page_size: 20,
            total_items: 1,
            total_pages: 1,
            has_next: false,
            has_previous: false,
          },
        })
      ),
      http.post(`${origin}/files/uploads`, async ({ request }) => {
        expect(await request.json()).toMatchObject({
          purpose: "PORTFOLIO_EVIDENCE",
          content_type: "application/pdf",
        })
        return HttpResponse.json({
          data: {
            upload_type: "SINGLE",
            upload_session_id: "upload",
            file_id: "evidence",
            upload_url: "https://storage.example.test/upload",
            required_headers: {},
          },
        })
      }),
      http.put(
        "https://storage.example.test/upload",
        () => new HttpResponse(null, { status: 200 })
      ),
      http.post(`${origin}/files/uploads/upload/complete`, () =>
        HttpResponse.json({ data: { id: "evidence", status: "READY" } })
      ),
      http.post(`${origin}/me/portfolio-records`, async ({ request }) => {
        submitted = (await request.json()) as Record<string, unknown>
        return HttpResponse.json(
          {
            data: {
              ...record,
              id: "new-skill",
              kind: "SKILL",
              status: "PENDING",
            },
          },
          { status: 201 }
        )
      })
    )
    renderWithProviders(<PortfolioSubmissionPage kind="SKILL" />)
    await userEvent.click(
      await screen.findByRole("combobox", { name: /Skill/ })
    )
    await userEvent.click(
      await screen.findByRole("option", { name: "First aid" })
    )
    await userEvent.upload(
      screen.getByLabelText(/Certificate or supporting evidence/),
      new File(["%PDF-1.4 synthetic evidence"], "skill.pdf", {
        type: "application/pdf",
      })
    )
    await waitFor(() => expect(screen.getByText("skill.pdf")).toBeVisible())
    await userEvent.click(
      screen.getByRole("button", { name: "Submit for review" })
    )
    await waitFor(() =>
      expect(navigation.push).toHaveBeenCalledWith(
        "/dashboard/my-skills-achievements/new-skill"
      )
    )
    expect(submitted).toMatchObject({
      kind: "SKILL",
      skill_id: skillId,
      title: "First aid",
      document_file_id: "evidence",
      category_id: null,
    })
    expect(submitted?.request_id).toMatch(/^[0-9a-f-]{36}$/)
  })
  it("requires a catalog skill and evidence before submission", async () => {
    renderWithProviders(<PortfolioSubmissionPage kind="SKILL" />)
    await userEvent.click(
      await screen.findByRole("button", { name: "Submit for review" })
    )
    expect(
      await screen.findByText("Choose a skill from the catalog.")
    ).toBeVisible()
    expect(
      screen.getByText("Attach a PDF certificate or supporting document.")
    ).toBeVisible()
    expect(navigation.push).not.toHaveBeenCalled()
  })
  it("preserves revised details on server failure and retries with the reviewed version", async () => {
    const requests: unknown[] = []
    server.use(
      http.put(
        `${origin}/me/portfolio-records/record/resubmit`,
        async ({ request }) => {
          requests.push(await request.json())
          return requests.length === 1
            ? HttpResponse.json(
                { detail: "The submission changed. Reload and try again." },
                { status: 409 }
              )
            : HttpResponse.json({
                data: { ...record, status: "PENDING", version: 3 },
              })
        }
      )
    )
    renderWithProviders(<PortfolioSubmissionPage id="record" />)
    const title = await screen.findByLabelText(/Achievement title/)
    await userEvent.clear(title)
    await userEvent.type(title, "Updated leadership award")
    await userEvent.click(
      screen.getByRole("button", { name: "Resubmit for review" })
    )
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "The submission changed"
    )
    expect(title).toHaveValue("Updated leadership award")
    expect(requests[0]).toMatchObject({
      title: "Updated leadership award",
      version: 2,
      document_file_id: "file",
    })
    await userEvent.click(
      screen.getByRole("button", { name: "Resubmit for review" })
    )
    await waitFor(() =>
      expect(navigation.push).toHaveBeenCalledWith(
        "/dashboard/my-skills-achievements/record"
      )
    )
  })
  it("requires meaningful change feedback, retains it after failure, and sends the selected version", async () => {
    const requests: unknown[] = []
    server.use(
      http.post(
        `${origin}/portfolio-records/record/decision`,
        async ({ request }) => {
          requests.push(await request.json())
          return HttpResponse.json(
            { detail: "Review access changed" },
            { status: 403 }
          )
        }
      )
    )
    const { queryClient } = renderWithProviders(
      <PortfolioRecordDetailPage id="record" staff />
    )
    await userEvent.click(
      await screen.findByRole("button", { name: "Other actions" })
    )
    await userEvent.click(
      await screen.findByRole("menuitem", { name: "Request changes" })
    )
    const dialog = await screen.findByRole("alertdialog")
    await userEvent.click(
      within(dialog).getByRole("button", { name: "Request changes" })
    )
    expect(await within(dialog).findByText(/Enter a reason/)).toBeVisible()
    const editor = within(dialog).getByRole("textbox", { name: /Reason/ })
    await userEvent.click(editor)
    await userEvent.type(editor, "Attach the complete certificate")
    act(() =>
      queryClient.setQueriesData<EvidenceRecord>(
        { queryKey: ["portfolio-records", "staff"] },
        (data) => (data ? { ...data, version: 3 } : data)
      )
    )
    await userEvent.click(
      within(dialog).getByRole("button", { name: "Request changes" })
    )
    await waitFor(() => expect(requests).toHaveLength(1))
    expect(requests[0]).toMatchObject({
      action: "request_revision",
      version: 2,
    })
    expect((requests[0] as { comment: string }).comment).toContain(
      "Attach the complete certificate"
    )
    expect(editor).toHaveTextContent("Attach the complete certificate")
    expect(await within(dialog).findByRole("alert")).toHaveTextContent(
      "Review access changed"
    )
  })
})
