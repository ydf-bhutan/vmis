import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { AdminFeedbackPage } from "@/features/feedback/pages/admin-feedback-page"
import { FeedbackSettingsPage } from "@/features/feedback/pages/feedback-settings-page"
import { FeedbackPage } from "@/features/feedback/pages/feedback-page"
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
  has_submitted: false,
}

beforeEach(() => {
  setAccessToken("synthetic-feedback-token")
  server.use(
    http.get(`${origin}/auth/me`, () => HttpResponse.json({ data: user })),
    http.get(`${origin}/feedback/form`, () => HttpResponse.json({ data: form }))
  )
})

describe("overall feedback", () => {
  it("requires review after submitting against a superseded form version", async () => {
    let activeForm = form
    const nextForm = {
      ...form,
      id: "44444444-4444-4444-8444-444444444444",
      version: 2,
      questions: [
        {
          ...questions[0],
          id: "55555555-5555-4555-8555-555555555555",
          prompt: "Rate the updated dashboard",
        },
      ],
    }
    server.use(
      http.get(`${origin}/feedback/form`, () =>
        HttpResponse.json({ data: activeForm })
      ),
      http.get(`${origin}/feedback/submissions/me`, () =>
        HttpResponse.json({
          data: [],
          meta: { page: 1, page_size: 10, total_items: 0, total_pages: 0 },
        })
      ),
      http.post(`${origin}/feedback/submissions`, () => {
        activeForm = nextForm
        return HttpResponse.json(
          { detail: "The form changed" },
          { status: 409 }
        )
      })
    )
    const user = userEvent.setup()
    renderWithProviders(<UserFeedbackPage />)
    const rating = await screen.findByRole("radio", { name: "4 out of 5" })
    await user.click(rating.parentElement!)
    await user.click(screen.getByRole("button", { name: "Submit feedback" }))
    await user.click(
      await screen.findByRole("button", { name: "Review current form" })
    )
    const updated = await screen.findByRole("radiogroup", {
      name: "Rate the updated dashboard",
    })
    expect(
      within(updated).getByRole("radio", { name: "4 out of 5" })
    ).not.toBeChecked()
  })

  it("allows a settings-only user to manage questions and submit feedback without response access", async () => {
    server.use(
      http.get(`${origin}/auth/me`, () =>
        HttpResponse.json({
          data: { ...user, permissions: ["feedback.settings.manage"] },
        })
      ),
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
      http.get(`${origin}/feedback/submissions/me`, () =>
        HttpResponse.json({
          data: [],
          meta: { page: 1, page_size: 10, total_items: 0, total_pages: 0 },
        })
      )
    )
    renderWithProviders(<FeedbackPage />)
    expect(
      await screen.findByRole("heading", { name: "Feedback questions" })
    ).toBeVisible()
    expect(
      screen.queryByRole("tab", { name: "Summary" })
    ).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole("tab", { name: "Your feedback" }))
    expect(
      await screen.findByRole("button", { name: "Submit feedback" })
    ).toBeVisible()
  })

  it("submits scales, single and multiple choices, and text answers", async () => {
    const newQuestions = [
      {
        ...questions[0],
        id: "scale",
        question_type: "LINEAR_SCALE",
        prompt: "Scale",
        scale_min: 0,
        scale_max: 10,
        scale_min_label: "Low",
        scale_max_label: "High",
      },
      {
        ...questions[0],
        id: "single",
        question_type: "MULTIPLE_CHOICE",
        prompt: "Choose one",
        options: ["One", "Two"],
      },
      {
        ...questions[0],
        id: "multi",
        question_type: "CHECKBOX",
        prompt: "Choose several",
        options: ["Alpha", "Beta"],
      },
      {
        ...questions[1],
        id: "short",
        question_type: "SHORT_ANSWER",
        prompt: "Short",
        is_required: true,
      },
      {
        ...questions[1],
        id: "paragraph",
        question_type: "PARAGRAPH",
        prompt: "Paragraph",
        is_required: true,
      },
    ]
    let payload: { answers: unknown[] } | undefined
    server.use(
      http.get(`${origin}/feedback/form`, () =>
        HttpResponse.json({ data: { ...form, questions: newQuestions } })
      ),
      http.post(`${origin}/feedback/submissions`, async ({ request }) => {
        payload = (await request.json()) as { answers: unknown[] }
        return HttpResponse.json({ data: { id: "submitted" } })
      })
    )
    renderWithProviders(<UserFeedbackPage />)
    await userEvent.click(
      within(
        await screen.findByRole("radiogroup", { name: "Scale" })
      ).getByRole("radio", { name: "0 out of 10" })
    )
    await userEvent.click(
      within(screen.getByRole("radiogroup", { name: "Choose one" })).getByRole(
        "radio",
        { name: "Two" }
      )
    )
    await userEvent.click(screen.getByRole("checkbox", { name: "Alpha" }))
    await userEvent.click(screen.getByRole("checkbox", { name: "Beta" }))
    await userEvent.type(screen.getByRole("textbox", { name: "Short" }), "123")
    await userEvent.type(
      screen.getByRole("textbox", { name: "Paragraph" }),
      "Example"
    )
    await userEvent.click(
      screen.getByRole("button", { name: "Submit feedback" })
    )
    await waitFor(() => expect(payload).toBeDefined())
    expect(payload?.answers).toEqual(
      expect.arrayContaining([
        { question_id: "scale", rating_value: 0 },
        { question_id: "single", selected_options: ["Two"] },
        { question_id: "multi", selected_options: ["Alpha", "Beta"] },
        { question_id: "short", text_value: "123" },
        { question_id: "paragraph", text_value: "Example" },
      ])
    )
  })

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
    const fifthStar = within(rating).getByRole("radio", { name: "5 out of 5" })
    await userEvent.click(fifthStar.closest("label")!)
    expect(fifthStar).toBeChecked()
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
      within(rating).getByRole("radio", { name: "5 out of 5" })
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
            choices: [
              {
                question_key: "choice-key",
                prompt: "Choose areas",
                position: 3,
                question_type: "CHECKBOX",
                responses: 2,
                distribution: { Search: 2, Navigation: 1 },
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
    expect(
      screen.queryByRole("tab", { name: "Manage questions" })
    ).not.toBeInTheDocument()
    expect(screen.getByText("Respondents")).toBeVisible()
    expect(screen.getByText("Active questions")).toBeVisible()
    expect(screen.getByRole("tab", { name: "Bar" })).toBeVisible()
    expect(screen.getByRole("tab", { name: "Pie" })).toBeVisible()
    expect(await screen.findByText("Faster search would help")).toBeVisible()
    expect(screen.getByText("Choose areas")).toBeVisible()
    expect(screen.getByText("2 (100%)")).toBeVisible()
    await userEvent.click(screen.getByRole("tab", { name: "Question" }))
    expect(await screen.findByText("Average rating")).toBeVisible()
    await userEvent.click(screen.getByRole("combobox", { name: "Question" }))
    await userEvent.click(
      await screen.findByRole("option", { name: /What should improve/ })
    )
    expect(await screen.findByText("Faster search would help")).toBeVisible()
    expect(screen.getByLabelText("Search responses")).toBeVisible()
    await userEvent.click(screen.getByRole("combobox", { name: "Question" }))
    await userEvent.click(
      await screen.findByRole("option", { name: /Choose areas/ })
    )
    expect(
      screen.getByText("Respondents may select more than one option.")
    ).toBeVisible()
    expect(screen.queryByLabelText("Search responses")).not.toBeInTheDocument()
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
          data: deleted ? [] : [submission],
          meta: {
            page: 1,
            page_size: 10,
            total_items: deleted ? 0 : 1,
            total_pages: 1,
          },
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
      await screen.findByRole("columnheader", { name: "Overall rating" })
    ).toBeVisible()
    expect(await screen.findByText(/03 Nov 2026/)).toBeVisible()
    expect(screen.getByRole("cell", { name: "5 out of 5" })).toBeVisible()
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
    expect(await screen.findByText("No feedback yet")).toBeVisible()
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

  it("retains a saved draft and retries publication without saving it twice", async () => {
    let writes = 0
    let publishAttempts = 0
    let data = {
      published_version: 1,
      editable_version: 1,
      has_unpublished_changes: false,
      published_at: form.published_at,
      questions,
    }
    server.use(
      http.get(`${origin}/admin/feedback/settings`, () =>
        HttpResponse.json({ data })
      ),
      http.put(`${origin}/admin/feedback/settings`, async ({ request }) => {
        writes += 1
        const body = (await request.json()) as { questions: typeof questions }
        data = {
          ...data,
          editable_version: 2,
          has_unpublished_changes: true,
          questions: body.questions,
        }
        return HttpResponse.json({ data })
      }),
      http.post(`${origin}/admin/feedback/settings/publish`, () => {
        publishAttempts += 1
        if (publishAttempts === 1)
          return HttpResponse.json(
            { detail: "Publish unavailable" },
            { status: 503 }
          )
        data = { ...data, published_version: 2, has_unpublished_changes: false }
        return HttpResponse.json({ data })
      })
    )
    renderWithProviders(<FeedbackSettingsPage />)
    await userEvent.click(
      (await screen.findAllByRole("button", { name: "Edit question" }))[0]
    )
    const editor = await screen.findByRole("region", { name: "Edit question" })
    await userEvent.clear(within(editor).getByLabelText("Question"))
    await userEvent.type(
      within(editor).getByLabelText("Question"),
      "Updated question"
    )
    await userEvent.click(
      within(editor).getByRole("button", { name: "Update question" })
    )
    expect(
      await screen.findByText(/Changes could not be published/)
    ).toBeVisible()
    expect(screen.getByText("Updated question")).toBeVisible()
    await userEvent.click(screen.getByRole("button", { name: "Retry" }))
    await waitFor(() => expect(publishAttempts).toBe(2))
    await waitFor(() =>
      expect(
        screen.queryByRole("button", { name: "Retry" })
      ).not.toBeInTheDocument()
    )
    expect(writes).toBe(1)
    expect(screen.getByText("Updated question")).toBeVisible()
  })

  it("automatically publishes question changes from the feedback page", async () => {
    let saved: { expected_version: number; questions: unknown[] } | undefined
    let published = 0
    let version = 1
    let remoteQuestions: unknown[] = questions
    let draft = false
    server.use(
      http.get(`${origin}/auth/me`, () =>
        HttpResponse.json({
          data: {
            ...user,
            permissions: ["feedback.view", "feedback.settings.manage"],
          },
        })
      ),
      http.get(`${origin}/admin/feedback/analytics`, () =>
        HttpResponse.json({
          data: {
            total_submissions: 0,
            respondents: 0,
            active_questions: 0,
            written_respondents: 0,
            average_overall: null,
            average_usability: null,
            average_features: null,
            average_performance: null,
            ratings: [],
            written: [],
            choices: [],
            roles: [],
            trends: [],
          },
        })
      ),
      http.get(`${origin}/admin/feedback/settings`, () =>
        HttpResponse.json({
          data: {
            published_version: draft ? version - 1 : version,
            editable_version: version,
            has_unpublished_changes: draft,
            published_at: form.published_at,
            questions: remoteQuestions,
          },
        })
      ),
      http.put(`${origin}/admin/feedback/settings`, async ({ request }) => {
        saved = (await request.json()) as typeof saved
        remoteQuestions = saved!.questions
        version += 1
        draft = true
        return HttpResponse.json({
          data: {
            published_version: version - 1,
            editable_version: version,
            has_unpublished_changes: true,
            published_at: form.published_at,
            questions: remoteQuestions,
          },
        })
      }),
      http.post(`${origin}/admin/feedback/settings/publish`, () => {
        published += 1
        draft = false
        return HttpResponse.json({
          data: {
            published_version: version,
            editable_version: version,
            has_unpublished_changes: false,
            published_at: "2026-11-04T10:00:00Z",
            questions: remoteQuestions,
          },
        })
      })
    )
    renderWithProviders(<AdminFeedbackPage />)
    await userEvent.click(
      await screen.findByRole("tab", { name: "Manage questions" })
    )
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
    await userEvent.click(screen.getByRole("button", { name: "Add question" }))
    const cancelledEditor = screen.getByRole("region", { name: "New question" })
    await userEvent.type(
      within(cancelledEditor).getByLabelText("Question"),
      "Unfinished question"
    )
    await userEvent.click(
      within(cancelledEditor).getByRole("button", { name: "Cancel" })
    )
    expect(screen.queryByText("Unfinished question")).not.toBeInTheDocument()
    expect(published).toBe(0)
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
    await waitFor(() => expect(published).toBe(1))
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Add question" })).toBeEnabled()
    )
    await userEvent.click(screen.getByRole("button", { name: "Add question" }))
    const editor = await screen.findByRole("region", { name: "New question" })
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument()
    expect(within(editor).getAllByText("Answer format")).toHaveLength(1)
    await userEvent.click(
      within(editor).getByRole("combobox", { name: "Answer format" })
    )
    expect(await screen.findByRole("option", { name: "Rating" })).toBeVisible()
    for (const name of [
      "Face rating",
      "Linear scale",
      "Multiple choice",
      "Checkboxes",
      "Short answer",
      "Paragraph",
    ]) {
      expect(screen.getByRole("option", { name })).toBeVisible()
    }
    await userEvent.click(screen.getByRole("option", { name: "Face rating" }))
    expect(
      within(editor).getByRole("img", { name: /five faces/i })
    ).toBeVisible()
    await userEvent.type(
      within(editor).getByLabelText("Question"),
      "How helpful was VMIS today?"
    )
    await userEvent.click(screen.getByRole("tab", { name: "Summary" }))
    await userEvent.click(screen.getByRole("tab", { name: "Manage questions" }))
    expect(within(editor).getByLabelText("Question")).toHaveValue(
      "How helpful was VMIS today?"
    )
    expect(published).toBe(1)
    await userEvent.click(
      within(editor).getByRole("button", { name: "Add question" })
    )
    expect(screen.getByText(/How helpful was VMIS today/)).toBeVisible()
    await waitFor(() => expect(published).toBe(2))
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Add question" })).toBeEnabled()
    )
    await userEvent.click(screen.getByRole("tab", { name: "Summary" }))
    await userEvent.click(screen.getByRole("tab", { name: "Manage questions" }))
    expect(screen.getByText(/How helpful was VMIS today/)).toBeVisible()
    await waitFor(() => expect(saved).toBeDefined())
    expect(saved).toMatchObject({ expected_version: 2 })
    expect(saved!.questions).toHaveLength(2)
    expect(saved!.questions[1]).toMatchObject({
      question_type: "RATING",
      rating_style: "FACES",
    })
    expect(
      screen.queryByRole("button", { name: "Save changes" })
    ).not.toBeInTheDocument()
  })
})
