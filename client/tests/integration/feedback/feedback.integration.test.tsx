import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { AdminFeedbackPage } from "@/features/feedback/pages/admin-feedback-page"
import { FeedbackSettingsPage } from "@/features/feedback/pages/feedback-settings-page"
import { MyFeedbackDetailPage } from "@/features/feedback/pages/my-feedback-detail-page"
import { UserFeedbackPage } from "@/features/feedback/pages/user-feedback-page"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"

const origin = "https://api.vmis.test/api/v1"
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: vi.fn() }),
}))
const user = {
  id: "feedback-user",
  username: "feedback-user",
  email: "feedback@example.com",
  status: "ACTIVE",
  permissions: ["feedback.submit", "feedback.delete_own"],
}
const questions = [
  {
    id: "11111111-1111-4111-8111-111111111111",
    question_key: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
    question_type: "RATING",
    prompt: "How would you rate VMIS?",
    is_required: true,
    is_active: true,
    position: 1,
    text_limit: null,
    metric_key: "OVERALL",
  },
  {
    id: "22222222-2222-4222-8222-222222222222",
    question_key: "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
    question_type: "TEXT",
    prompt: "What should improve?",
    is_required: false,
    is_active: true,
    position: 2,
    text_limit: 500,
    metric_key: null,
  },
]
const form = {
  id: "33333333-3333-4333-8333-333333333333",
  version: 1,
  published_at: "2026-11-03T10:00:00Z",
  questions,
}

beforeEach(() => {
  setAccessToken("synthetic-feedback-token")
  server.use(
    http.get(`${origin}/auth/me`, () => HttpResponse.json({ data: user })),
    http.get(`${origin}/feedback/form`, () => HttpResponse.json({ data: form }))
  )
})

describe("overall feedback", () => {
  it("renders dynamic questions, validates required answers and submits values", async () => {
    let payload: unknown
    server.use(
      http.post(`${origin}/feedback/submissions`, async ({ request }) => {
        payload = await request.json()
        return HttpResponse.json({
          data: {
            id: "submission",
            user_id: user.id,
            user_name: "Feedback User",
            user_email: user.email,
            role_code: "VOLUNTEER",
            role_label: "Volunteer",
            form_version: 1,
            overall_rating: 5,
            submitted_at: "2026-11-03T10:00:00Z",
            answers: [],
          },
        })
      })
    )
    renderWithProviders(<UserFeedbackPage />)
    expect(await screen.findByText(/How would you rate VMIS/)).toBeVisible()
    expect(screen.getByText(/What should improve/)).toBeVisible()
    await userEvent.click(
      screen.getByRole("button", { name: "Submit feedback" })
    )
    expect(await screen.findByText("This question is required.")).toBeVisible()

    const rating = screen.getByRole("radiogroup", {
      name: "How would you rate VMIS?",
    })
    await userEvent.click(
      within(rating).getByRole("radio", { name: "5 stars" })
    )
    await userEvent.type(screen.getByRole("textbox"), "...")
    await userEvent.click(
      screen.getByRole("button", { name: "Submit feedback" })
    )
    expect(
      await screen.findByText("Use words, not only numbers or symbols.")
    ).toBeVisible()
    await userEvent.clear(screen.getByRole("textbox"))
    await userEvent.type(screen.getByRole("textbox"), "1234567890")
    await userEvent.click(
      screen.getByRole("button", { name: "Submit feedback" })
    )
    expect(
      await screen.findByText("Use words, not only numbers or symbols.")
    ).toBeVisible()
    await userEvent.clear(screen.getByRole("textbox"))
    await userEvent.type(screen.getByRole("textbox"), "Faster search")
    await userEvent.click(
      screen.getByRole("button", { name: "Submit feedback" })
    )
    await waitFor(() => expect(payload).toBeDefined())
    expect(payload).toMatchObject({
      form_version_id: form.id,
      answers: [
        { question_id: questions[0].id, rating_value: 5 },
        { question_id: questions[1].id, text_value: "Faster search" },
      ],
    })
    expect(await screen.findByText("Feedback submitted")).toBeVisible()
  })

  it("allows optional written questions to be skipped", async () => {
    let payload: { answers?: unknown[] } | undefined
    server.use(
      http.post(`${origin}/feedback/submissions`, async ({ request }) => {
        payload = (await request.json()) as { answers?: unknown[] }
        return HttpResponse.json({
          data: {
            id: "rating-only-submission",
            user_id: user.id,
            user_name: "Feedback User",
            user_email: user.email,
            role_code: "VOLUNTEER",
            role_label: "Volunteer",
            form_version: 1,
            overall_rating: 5,
            written_excerpt: null,
            submitted_at: "2026-11-03T10:00:00Z",
            answers: [],
          },
        })
      })
    )
    renderWithProviders(<UserFeedbackPage />)
    const rating = await screen.findByRole("radiogroup", {
      name: "How would you rate VMIS?",
    })
    await userEvent.click(
      within(rating).getByRole("radio", { name: "5 stars" })
    )
    await userEvent.click(
      screen.getByRole("button", { name: "Submit feedback" })
    )
    await waitFor(() => expect(payload).toBeDefined())
    expect(payload?.answers).toEqual([
      { question_id: questions[0].id, rating_value: 5 },
    ])
    expect(
      screen.queryByText(/Provide at least one written feedback response/i)
    ).not.toBeInTheDocument()
  })

  it("shows analytics, filtered submissions and complete submission details", async () => {
    server.use(
      http.get(`${origin}/auth/me`, () =>
        HttpResponse.json({
          data: {
            ...user,
            permissions: [
              "feedback.view",
              "feedback.export",
              "feedback.delete",
            ],
          },
        })
      ),
      http.get(`${origin}/admin/feedback/analytics`, () =>
        HttpResponse.json({
          data: {
            total_submissions: 2,
            respondents: 2,
            active_questions: 2,
            written_respondents: 1,
            average_overall: 4.5,
            average_usability: 4,
            average_features: 3.5,
            average_performance: 4.25,
            ratings: [
              {
                question_key: questions[0].question_key,
                prompt: questions[0].prompt,
                position: 1,
                average: 4.5,
                responses: 2,
                distribution: { 1: 0, 2: 0, 3: 0, 4: 1, 5: 1 },
              },
            ],
            written: [
              {
                question_key: questions[1].question_key,
                prompt: questions[1].prompt,
                position: 2,
                responses: 1,
              },
            ],
            roles: [
              {
                role_code: "VOLUNTEER",
                role_label: "Volunteer",
                submissions: 2,
                average_rating: 4.5,
              },
            ],
            trends: [{ date: "2026-11-03", submissions: 2 }],
          },
        })
      ),
      http.get(`${origin}/admin/feedback/submissions`, () =>
        HttpResponse.json({
          data: [
            {
              id: "44444444-4444-4444-8444-444444444444",
              user_id: user.id,
              user_name: "Feedback User",
              user_email: user.email,
              role_code: "VOLUNTEER",
              role_label: "Volunteer",
              form_version: 1,
              overall_rating: 5,
              submitted_at: "2026-11-03T10:00:00Z",
            },
          ],
          meta: { page: 1, page_size: 10, total_items: 1, total_pages: 1 },
        })
      ),
      http.get(`${origin}/admin/feedback/qualitative`, () =>
        HttpResponse.json({
          data: [
            {
              submission_id: "44444444-4444-4444-8444-444444444444",
              question_key: questions[1].question_key,
              question_prompt: questions[1].prompt,
              response: "Faster search would help",
              user_name: "Feedback User",
              role_code: "VOLUNTEER",
              role_label: "Volunteer",
              submitted_at: "2026-11-03T10:00:00Z",
            },
          ],
          meta: { page: 1, page_size: 10, total_items: 1, total_pages: 1 },
        })
      ),
      http.get(`${origin}/admin/feedback/submissions/:id`, () =>
        HttpResponse.json({
          data: {
            id: "44444444-4444-4444-8444-444444444444",
            user_id: user.id,
            user_name: "Feedback User",
            user_email: user.email,
            role_code: "VOLUNTEER",
            role_label: "Volunteer",
            form_version: 1,
            overall_rating: 5,
            submitted_at: "2026-11-03T10:00:00Z",
            answers: [
              {
                question_id: questions[0].id,
                question_key: questions[0].question_key,
                question_type: "RATING",
                question_prompt: questions[0].prompt,
                position: 1,
                rating_value: 5,
                text_value: null,
              },
              {
                question_id: questions[1].id,
                question_key: questions[1].question_key,
                question_type: "TEXT",
                question_prompt: questions[1].prompt,
                position: 2,
                rating_value: null,
                text_value: "<script>alert('xss')</script> stays plain text",
              },
            ],
          },
        })
      )
    )
    renderWithProviders(<AdminFeedbackPage />)
    expect(await screen.findByText("2 valid responses")).toBeVisible()
    expect(screen.getByText("Respondents")).toBeVisible()
    expect(screen.getByText("Active questions")).toBeVisible()
    expect(screen.getByRole("button", { name: "Bar" })).toBeVisible()
    expect(screen.getByRole("button", { name: "Pie" })).toBeVisible()
    await userEvent.click(screen.getByRole("tab", { name: "Question" }))
    expect(await screen.findByText("Average rating")).toBeVisible()
    await userEvent.click(screen.getByRole("combobox", { name: "Question" }))
    await userEvent.click(
      await screen.findByRole("option", { name: /What should improve/ })
    )
    expect(await screen.findByText("Faster search would help")).toBeVisible()
    expect(screen.getByLabelText("Search questions or responses")).toBeVisible()
    await userEvent.click(screen.getByRole("tab", { name: "Individual" }))
    expect(await screen.findByText("Feedback User")).toBeVisible()
    expect(screen.getByLabelText("Search respondents")).toBeVisible()
    expect(screen.getByRole("combobox", { name: "Role" })).toBeVisible()
    expect(screen.getByRole("combobox", { name: "Sort" })).toBeVisible()
    expect(screen.queryByLabelText("From")).not.toBeInTheDocument()
    expect(screen.queryByLabelText("To")).not.toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Export" })).toBeVisible()
    expect(await screen.findByText(user.email, { exact: false })).toBeVisible()
    expect(screen.queryByText("Submission ID:")).not.toBeInTheDocument()
    expect(screen.getByText("How would you rate VMIS?")).toBeVisible()
    expect(screen.getByText("5 out of 5")).toBeVisible()
    expect(
      screen.getByText("<script>alert('xss')</script> stays plain text")
    ).toBeVisible()
    expect(document.querySelector("script")).toBeNull()
    await userEvent.click(
      screen.getByRole("button", { name: "Delete response" })
    )
    const deleteDialog = await screen.findByRole("alertdialog")
    expect(
      within(deleteDialog).getByText(/Analytics, response counts, and exports/)
    ).toBeVisible()
    await userEvent.click(
      within(deleteDialog).getByRole("button", { name: "Cancel" })
    )
  })

  it("shows and deletes the signed-in user's own feedback", async () => {
    let deleted = false
    const submission = {
      id: "44444444-4444-4444-8444-444444444444",
      user_id: user.id,
      user_name: "Feedback User",
      user_email: user.email,
      role_code: "VOLUNTEER",
      role_label: "Volunteer",
      form_version: 1,
      overall_rating: 5,
      written_excerpt: "Faster search would make VMIS easier to use.",
      submitted_at: "2026-11-03T10:00:00Z",
      status: "SUBMITTED",
    }
    server.use(
      http.get(`${origin}/feedback/submissions/me`, () =>
        HttpResponse.json({
          data: [submission],
          meta: { page: 1, page_size: 10, total_items: 1, total_pages: 1 },
        })
      ),
      http.get(`${origin}/feedback/submissions/me/:id`, () =>
        HttpResponse.json({
          data: {
            ...submission,
            answers: [
              {
                question_id: questions[0].id,
                question_key: questions[0].question_key,
                question_type: "RATING",
                question_prompt: questions[0].prompt,
                position: 1,
                rating_value: 5,
                text_value: null,
              },
            ],
          },
        })
      ),
      http.delete(`${origin}/feedback/submissions/me/:id`, () => {
        deleted = true
        return new HttpResponse(null, { status: 204 })
      })
    )
    renderWithProviders(<UserFeedbackPage />)
    expect(await screen.findByText("Your feedback")).toBeVisible()
    expect(
      await screen.findByRole("columnheader", { name: "Sl. No." })
    ).toBeVisible()
    expect(
      screen.getByRole("columnheader", { name: "Overall rating" })
    ).toBeVisible()
    expect(await screen.findByText(/03 Nov 2026/)).toBeVisible()
    expect(screen.getByRole("cell", { name: "1" })).toBeVisible()
    expect(
      screen.getByRole("button", { name: /View feedback shared/ })
    ).toHaveAttribute(
      "href",
      "/dashboard/feedback/44444444-4444-4444-8444-444444444444"
    )
    await userEvent.click(
      screen.getByRole("button", { name: /Delete feedback shared/ })
    )
    const dialog = await screen.findByRole("alertdialog")
    await userEvent.click(
      within(dialog).getByRole("button", { name: "Cancel" })
    )
    expect(deleted).toBe(false)
    await userEvent.click(
      screen.getByRole("button", { name: /Delete feedback shared/ })
    )
    await userEvent.click(
      within(await screen.findByRole("alertdialog")).getByRole("button", {
        name: "Delete feedback",
      })
    )
    await waitFor(() => expect(deleted).toBe(true))
  })

  it("shows the owned feedback detail and confirms permitted deletion", async () => {
    const id = "44444444-4444-4444-8444-444444444444"
    server.use(
      http.get(`${origin}/feedback/submissions/me/:id`, () =>
        HttpResponse.json({
          data: {
            id,
            user_id: user.id,
            user_name: "Feedback User",
            user_email: user.email,
            role_code: "VOLUNTEER",
            role_label: "Volunteer",
            form_version: 1,
            overall_rating: 5,
            written_excerpt: null,
            submitted_at: "2026-11-03T10:00:00Z",
            status: "SUBMITTED",
            answers: [
              {
                question_id: questions[0].id,
                question_key: questions[0].question_key,
                question_type: "RATING",
                question_prompt: questions[0].prompt,
                position: 1,
                rating_value: 5,
                text_value: null,
              },
            ],
          },
        })
      )
    )
    renderWithProviders(<MyFeedbackDetailPage id={id} />)
    expect(await screen.findByText("5 out of 5")).toBeVisible()
    const deleteButton = screen.getByRole("button", {
      name: "Delete feedback",
    })
    expect(deleteButton).toBeEnabled()
    expect(deleteButton).toHaveClass("bg-destructive")
    await userEvent.click(deleteButton)
    expect(await screen.findByRole("alertdialog")).toBeVisible()
  })

  it("hides own-feedback deletion when the admin has removed permission", async () => {
    const id = "55555555-5555-4555-8555-555555555555"
    server.use(
      http.get(`${origin}/auth/me`, () =>
        HttpResponse.json({
          data: { ...user, permissions: ["feedback.submit"] },
        })
      ),
      http.get(`${origin}/feedback/submissions/me/:id`, () =>
        HttpResponse.json({
          data: {
            id,
            user_id: user.id,
            user_name: "Feedback User",
            user_email: user.email,
            role_code: "VOLUNTEER",
            role_label: "Volunteer",
            form_version: 1,
            overall_rating: 5,
            written_excerpt: null,
            submitted_at: "2026-11-03T10:00:00Z",
            status: "SUBMITTED",
            answers: [
              {
                question_id: questions[0].id,
                question_key: questions[0].question_key,
                question_type: "RATING",
                question_prompt: questions[0].prompt,
                position: 1,
                rating_value: 5,
                text_value: null,
              },
            ],
          },
        })
      )
    )
    renderWithProviders(<MyFeedbackDetailPage id={id} />)
    expect(await screen.findByText("5 out of 5")).toBeVisible()
    expect(
      screen.queryByRole("button", { name: "Delete feedback" })
    ).not.toBeInTheDocument()
  })

  it("adds a settings question and saves the updated form", async () => {
    let saved: unknown
    let published = false
    server.use(
      http.get(`${origin}/admin/feedback/settings`, () =>
        HttpResponse.json({
          data: {
            published_version: 1,
            editable_version: 1,
            has_unpublished_changes: false,
            published_at: form.published_at,
            questions,
          },
        })
      ),
      http.put(`${origin}/admin/feedback/settings`, async ({ request }) => {
        saved = await request.json()
        return HttpResponse.json({
          data: {
            published_version: 1,
            editable_version: 2,
            has_unpublished_changes: true,
            published_at: form.published_at,
            questions,
          },
        })
      }),
      http.post(`${origin}/admin/feedback/settings/publish`, () => {
        published = true
        return HttpResponse.json({
          data: {
            published_version: 2,
            editable_version: 2,
            has_unpublished_changes: false,
            published_at: "2026-11-04T10:00:00Z",
            questions,
          },
        })
      })
    )
    renderWithProviders(<FeedbackSettingsPage />)
    expect(await screen.findByText(/How would you rate VMIS/)).toBeVisible()
    expect(screen.queryByText("Form status")).not.toBeInTheDocument()
    expect(screen.queryByText("Draft and publishing")).not.toBeInTheDocument()
    expect(screen.queryByText(/Published version/)).not.toBeInTheDocument()
    expect(
      screen.queryByText("The live form is up to date")
    ).not.toBeInTheDocument()
    expect(screen.queryByText("Rating · 1 to 5")).not.toBeInTheDocument()
    expect(screen.queryByText("Required")).not.toBeInTheDocument()
    expect(screen.queryByText("Active")).not.toBeInTheDocument()
    expect(
      screen.queryByRole("button", { name: "Preview" })
    ).not.toBeInTheDocument()
    expect(screen.queryByText("No saved draft")).not.toBeInTheDocument()
    expect(
      screen.queryByRole("button", { name: "Discard local changes" })
    ).not.toBeInTheDocument()
    await userEvent.click(
      screen.getAllByRole("button", { name: "Remove question" })[0]
    )
    const confirmation = await screen.findByRole("alertdialog")
    expect(
      within(confirmation).getByText("Delete this question?")
    ).toBeVisible()
    await userEvent.click(
      within(confirmation).getByRole("button", { name: "Cancel" })
    )
    expect(screen.getByText(/How would you rate VMIS/)).toBeVisible()
    await userEvent.click(
      screen.getAllByRole("button", { name: "Remove question" })[0]
    )
    await userEvent.click(
      within(await screen.findByRole("alertdialog")).getByRole("button", {
        name: "Delete question",
      })
    )
    expect(
      screen.queryByText(/How would you rate VMIS/)
    ).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole("button", { name: "Add question" }))
    const dialog = await screen.findByRole("dialog")
    expect(within(dialog).getAllByText("Answer format")).toHaveLength(1)
    await userEvent.click(
      within(dialog).getByRole("combobox", { name: "Answer format" })
    )
    expect(await screen.findByRole("option", { name: "Rating" })).toBeVisible()
    expect(
      screen.getByRole("option", { name: "Written response" })
    ).toBeVisible()
    expect(
      screen.queryByRole("option", { name: "Short answer" })
    ).not.toBeInTheDocument()
    expect(
      screen.queryByRole("option", { name: "Long answer" })
    ).not.toBeInTheDocument()
    await userEvent.click(
      screen.getByRole("option", { name: "Written response" })
    )
    await userEvent.type(
      within(dialog).getByLabelText("Question"),
      "Any final comments?"
    )
    await userEvent.click(
      within(dialog).getByRole("button", { name: "Add question" })
    )
    expect(screen.getByText(/Any final comments/)).toBeVisible()
    await userEvent.click(screen.getByRole("button", { name: "Save changes" }))
    await waitFor(() => expect(saved).toBeDefined())
    await waitFor(() => expect(published).toBe(true))
    expect(saved).toMatchObject({ expected_version: 1 })
    expect((saved as { questions: unknown[] }).questions).toHaveLength(2)
  })
})
