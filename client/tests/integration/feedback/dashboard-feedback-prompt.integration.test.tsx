import { act, screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { SidebarProvider } from "@/components/ui/sidebar"
import { AssistantSessionProvider } from "@/features/assistant/components/assistant-session"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { DashboardFeedbackPrompt } from "@/features/feedback/components/dashboard-feedback-prompt"
import {
  promptStorageKey,
  readPromptState,
} from "@/features/feedback/prompt-state"
import { server } from "@/tests/mocks/server"
import { renderWithProviders } from "@/tests/render"

vi.mock("next/navigation", () => ({
  usePathname: () => "/dashboard",
}))

const origin = "https://api.vmis.test/api/v1"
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
    http.get(`${origin}/auth/me`, () => HttpResponse.json({ data: user }))
  )
})

describe("dashboard feedback invitation", () => {
  it.each([
    {
      title: "requires the form when a second question is mandatory",
      questions: [questions[0], { ...questions[1], is_required: true }],
      action: "Tell us more",
    },
    {
      title:
        "shows faces for an available rating when the overall question uses checkboxes",
      questions: [
        {
          ...questions[0],
          question_type: "CHECKBOX",
          metric_key: null,
          options: ["Option 1", "Option 2"],
        },
        {
          ...questions[0],
          id: "44444444-4444-4444-8444-444444444444",
          prompt: "How would you rate the performance and reliability of VMIS?",
          metric_key: "PERFORMANCE",
          is_required: false,
          position: 2,
        },
      ],
      action: "Tell us more",
      displayedQuestion:
        "How would you rate the performance and reliability of VMIS?",
    },
    {
      title: "offers the form when there is no five-point rating",
      questions: [questions[1]],
      action: "Give feedback",
    },
    {
      title:
        "keeps a failed rating on retry and requests a review if the version changed",
      questions: [questions[0]],
      action: "Send feedback",
    },
  ])("$title", async ({ questions, action, displayedQuestion }) => {
    vi.stubGlobal(
      "matchMedia",
      vi.fn(() => ({
        matches: false,
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
      }))
    )
    const focus = vi.spyOn(document, "hasFocus").mockReturnValue(true)
    Object.defineProperty(navigator, "locks", {
      configurable: true,
      value: {
        request: async (_key: string, callback: () => unknown) => callback(),
      },
    })
    try {
      vi.useFakeTimers({
        toFake: ["setInterval", "clearInterval", "performance"],
      })
      localStorage.setItem(
        promptStorageKey(user.id),
        JSON.stringify({
          visits: 1,
          lastVisitAt: Date.now() - 45_000,
          lastActiveAt: Date.now() - 45_000,
        })
      )
      server.use(
        http.get(`${origin}/feedback/form`, () =>
          HttpResponse.json({ data: { ...form, questions } })
        )
      )
      renderWithProviders(
        <AssistantSessionProvider>
          <SidebarProvider>
            <DashboardFeedbackPrompt
              accountId={user.id}
              celebrationOpen={false}
            />
          </SidebarProvider>
        </AssistantSessionProvider>
      )
      await vi.waitFor(async () => {
        await act(() => vi.advanceTimersByTimeAsync(1000))
        expect(readPromptState(user.id).visits).toBe(2)
      })
      await act(() => vi.advanceTimersByTimeAsync(31_000))
      const invitation = await screen.findByRole("region", {
        name: "Share feedback about VMIS",
      })
      const card = within(invitation)
      if (displayedQuestion) {
        expect(
          card.getByRole("radiogroup", { name: displayedQuestion })
        ).toBeVisible()
      }
      if (action !== "Give feedback") {
        await userEvent.click(
          card.getByRole("radio", { name: "4 out of 5, Good" }).parentElement!
        )
      }
      if (action === "Send feedback") {
        const requests: unknown[] = []
        server.use(
          http.post(`${origin}/feedback/submissions`, async ({ request }) => {
            requests.push(await request.json())
            return HttpResponse.json(
              { detail: requests.length === 1 ? "Try again" : "Form changed" },
              { status: requests.length === 1 ? 503 : 409 }
            )
          })
        )
        await userEvent.click(card.getByRole("button", { name: action }))
        expect(await card.findByRole("alert")).toHaveTextContent(
          "Your rating is still here"
        )
        expect(
          card.getByRole("radio", { name: "4 out of 5, Good" })
        ).toBeChecked()
        await userEvent.click(
          await card.findByRole("button", { name: "Retry" })
        )
        expect(
          await card.findByRole("link", { name: "Review current form" })
        ).toBeVisible()
        expect(requests).toHaveLength(2)
        expect(requests[1]).toEqual(requests[0])
        return
      }
      if (action === "Tell us more") {
        expect(card.getByText(/more answers are required/i)).toBeVisible()
      } else {
        expect(card.queryByRole("radiogroup")).not.toBeInTheDocument()
      }
      expect(card.getByRole("link", { name: action })).toBeVisible()
      expect(
        card.queryByRole("button", { name: "Send feedback" })
      ).not.toBeInTheDocument()
    } finally {
      vi.useRealTimers()
      vi.unstubAllGlobals()
      focus.mockRestore()
      Reflect.deleteProperty(navigator, "locks")
    }
  })
})
