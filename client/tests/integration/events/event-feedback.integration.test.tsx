import { useState } from "react"
import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { expect, it, vi } from "vitest"
import { Tabs } from "@/components/ui/tabs"
import { setAccessToken } from "@/features/auth/lib/access-token"
import type {
  EventFeedbackFilters,
  EventFeedbackQuestion,
  EventRecord,
} from "@/features/events/api/events-api"
import { EventFeedbackTab } from "@/features/events/components/event-details/event-feedback-tab"
import {
  useEventFeedback,
  useEventFeedbackSummary,
} from "@/features/events/hooks/use-events"
import { encodeAttendanceQrPayload } from "@/features/events/lib/attendance-qr"
import { VolunteerEventDetailsPage } from "@/features/events/pages/volunteer-event-details-page"
import { VolunteerEventFeedbackPage } from "@/features/events/pages/volunteer-event-feedback-page"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { server } from "@/tests/mocks/server"
import { renderWithProviders } from "@/tests/render"

vi.mock("next/navigation", async (importOriginal) => ({
  ...(await importOriginal<typeof import("next/navigation")>()),
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
}))

const origin = "https://api.vmis.test/api/v1"
const event = {
  id: "feedback-event",
  title: "Community workshop",
  description: null,
  event_type_id: "type",
  event_type_name: "Workshop",
  created_by_user_id: "feedback-user",
  status: "COMPLETED",
  approval_status: "APPROVED",
  approval_comment: null,
  change_request_pending: false,
  cancelled_at: null,
  cancellation_reason: null,
  published_at: null,
  completed_at: "2026-11-10T12:00:00Z",
  archived_at: null,
  created_at: "2026-11-01T09:00:00Z",
  updated_at: "2026-11-10T12:00:00Z",
  start_at: "2026-11-10T09:00:00Z",
  end_at: "2026-11-10T12:00:00Z",
  service_hours: 3,
  participation_format: "IN_PERSON",
  venue_name: "Community Hall",
  meeting_platform: null,
  meeting_platform_name: null,
  meeting_link: null,
  registration_closes_at: null,
  capacity: 20,
  registered_count: 6,
  withdrawn_count: 0,
  participated_count: 6,
  absent_count: 0,
  attendance_review_count: 0,
  min_age: null,
  max_age: null,
  allowed_gender: "ALL",
  allowance_provided: false,
  allowance_amount: null,
  allowance_payment_basis: null,
  visibility_scope: "ALL_VOLUNTEERS",
  timezone_name: "Asia/Thimphu",
  sessions: [],
  required_skills: [],
  audience_organizations: [],
  audience_dzongkhags: [],
  focus_areas: [],
  sdgs: [],
  gnh_pillars: [],
  attachments: [],
  feedback_questions: [
    {
      id: "rating",
      prompt: "How was the workshop?",
      response_type: "RATING",
      required: true,
      options: [],
      rating_max: 10,
    },
    {
      id: "suggestion",
      prompt: "What would you change?",
      response_type: "LONG_TEXT",
      required: false,
      options: [],
      rating_max: 5,
    },
  ] satisfies EventFeedbackQuestion[],
} satisfies EventRecord

function authenticate(permissions: string[]) {
  setAccessToken("synthetic-access")
  server.use(
    http.get(`${origin}/auth/me`, () =>
      HttpResponse.json({ data: { id: "feedback-user", permissions } })
    )
  )
}

function OrganizerFeedback({ available = true }: { available?: boolean }) {
  const access = usePermissions()
  const [page, setPage] = useState(1)
  const [filters, setFilters] = useState<EventFeedbackFilters>({
    search: "",
    rating: "ALL",
    hasComment: false,
    sortBy: "newest",
  })
  const summary = useEventFeedbackSummary(event.id, "feedback-user", available)
  const responses = useEventFeedback(
    event.id,
    "feedback-user",
    page,
    filters,
    available
  )
  return (
    <Tabs defaultValue="feedback">
      <EventFeedbackTab
        context={{
          event: available ? event : { ...event, status: "OPEN" },
          access,
          formatDate: (value) => value ?? "",
          feedbackAvailable: available,
          feedbackPage: page,
          setFeedbackPage: setPage,
          feedbackQuery: responses,
          feedbackSummaryQuery: summary,
          feedbackFilters: filters,
          setFeedbackFilters: setFilters,
        }}
      />
    </Tabs>
  )
}

it("keeps all four tabs visible before responses are available", async () => {
  authenticate(["events.update"])
  const user = userEvent.setup()
  renderWithProviders(<OrganizerFeedback available={false} />)
  const tabs = within(
    screen.getByRole("tablist", { name: "Event feedback views" })
  )
  expect(tabs.getAllByRole("tab").map((tab) => tab.textContent)).toEqual([
    "Summary",
    "Question",
    "Individual",
    "Manage questions",
  ])
  for (const name of ["Summary", "Question", "Individual"]) {
    await user.click(tabs.getByRole("tab", { name }))
    expect(screen.getByText("Feedback unavailable")).toBeVisible()
  }
  await user.click(tabs.getByRole("tab", { name: "Manage questions" }))
  expect(
    await screen.findByRole("button", { name: "Edit question 1" })
  ).toBeVisible()
})

it("shows summary, question and individual views while keeping the questionnaire locked", async () => {
  authenticate(["events.update"])
  server.use(
    http.get(`${origin}/events/${event.id}/feedback/summary`, () =>
      HttpResponse.json({
        data: {
          total_responses: 6,
          ratings: {},
          questions: {
            rating: {
              answered_count: 6,
              option_counts: { 9: 6 },
              text_answers: [],
            },
            suggestion: {
              answered_count: 6,
              option_counts: {},
              text_answers: [
                "Start earlier",
                "Start earlier",
                "Share the schedule",
                "Invite more speakers",
                "Add a break",
                "Provide printed materials",
              ],
            },
          },
        },
      })
    ),
    http.get(`${origin}/events/${event.id}/feedback/answers`, ({ request }) => {
      const { searchParams } = new URL(request.url)
      expect(searchParams.get("question_id")).toBe("suggestion")
      return HttpResponse.json({
        data: [
          {
            id: "answer",
            answer: searchParams.get("search")
              ? "Filtered written answer"
              : "An answer from the full list",
            submitted_at: event.end_at,
          },
        ],
        meta: { page: 1, page_size: 10, total_items: 1, total_pages: 1 },
      })
    }),
    http.get(`${origin}/events/${event.id}/feedback`, () =>
      HttpResponse.json({
        data: [
          {
            id: "reply",
            volunteer_name: "Test participant",
            submitted_at: event.end_at,
            custom_answers: { rating: 9 },
          },
        ],
        meta: { page: 1, page_size: 1, total_items: 6 },
      })
    )
  )

  const user = userEvent.setup()
  renderWithProviders(<OrganizerFeedback />)

  const tabs = screen.getByRole("tablist", { name: "Event feedback views" })
  const summary = within(tabs).getByRole("tab", { name: "Summary" })
  expect(summary).toHaveAttribute("aria-selected", "true")
  expect(await screen.findByText("Submissions")).toBeVisible()
  const chartTabs = within(
    screen.getByRole("tablist", {
      name: "Chart type for How was the workshop?",
    })
  )
  await user.click(chartTabs.getByRole("tab", { name: "Pie" }))
  expect(chartTabs.getByRole("tab", { name: "Pie" })).toHaveAttribute(
    "aria-selected",
    "true"
  )
  await user.type(
    screen.getByRole("searchbox", { name: "Search questions" }),
    "change"
  )
  expect(screen.queryByText("1. How was the workshop?")).not.toBeInTheDocument()
  expect(screen.getAllByText("Start earlier")).toHaveLength(2)
  await user.click(screen.getByRole("button", { name: "Go to next page" }))
  expect(screen.getByText("Provide printed materials")).toBeVisible()

  await user.click(
    screen.getByRole("button", { name: "View all written answers" })
  )
  expect(
    screen.getByRole("combobox", { name: "Select feedback question" })
  ).toBeVisible()
  expect(await screen.findByText("An answer from the full list")).toBeVisible()
  await user.type(
    screen.getByRole("searchbox", { name: "Search written answers" }),
    "agenda"
  )
  expect(await screen.findByText("Filtered written answer")).toBeVisible()

  let exported: URLSearchParams | undefined
  server.use(
    http.get(`${origin}/events/${event.id}/feedback/export`, ({ request }) => {
      exported = new URL(request.url).searchParams
      return new HttpResponse("preview")
    })
  )
  const anchor = vi
    .spyOn(HTMLAnchorElement.prototype, "click")
    .mockImplementation(() => {})
  try {
    await user.click(screen.getByRole("button", { name: "Export" }))
    await user.click(
      await screen.findByRole("menuitem", { name: "Export as XLSX" })
    )
    await waitFor(() => expect(exported?.get("format")).toBe("xlsx"))
    expect(exported?.get("view")).toBe("question")
    expect(exported?.get("question_id")).toBe("suggestion")
    expect(exported?.get("search")).toBe("agenda")
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Export" })).toBeEnabled()
    )
  } finally {
    anchor.mockRestore()
  }

  await user.click(within(tabs).getByRole("tab", { name: "Individual" }))
  expect(await screen.findByText("Test participant")).toBeVisible()
  expect(screen.getByText("9 of 10")).toBeVisible()

  await user.click(
    await within(tabs).findByRole("tab", { name: "Manage questions" })
  )
  expect(
    screen.getByText(
      "Questions are locked because feedback has been submitted."
    )
  ).toBeVisible()
  expect(
    screen.queryByRole("button", { name: /Edit question/ })
  ).not.toBeInTheDocument()
})

it("edits questions in place and saves the questionnaire as a single draft", async () => {
  authenticate(["events.update"])
  const submitted: EventFeedbackQuestion[][] = []
  server.use(
    http.get(`${origin}/events/${event.id}/feedback/summary`, () =>
      HttpResponse.json({
        data: { total_responses: 0, ratings: {}, questions: {} },
      })
    ),
    http.get(`${origin}/events/${event.id}/feedback`, () =>
      HttpResponse.json({
        data: [],
        meta: { total_items: 0, page: 1, page_size: 1 },
      })
    ),
    http.put(
      `${origin}/events/${event.id}/feedback-questions`,
      async ({ request }) => {
        const { questions } = (await request.json()) as {
          questions: EventFeedbackQuestion[]
        }
        submitted.push(questions)
        if (submitted.length === 1) {
          return HttpResponse.json(
            { detail: "Please try again." },
            { status: 503 }
          )
        }
        return HttpResponse.json({
          data: { ...event, feedback_questions: questions },
        })
      }
    )
  )

  const user = userEvent.setup()
  renderWithProviders(<OrganizerFeedback />)
  const manage = await screen.findByRole("tab", { name: "Manage questions" })
  await user.click(manage)
  expect(
    screen.getByRole("heading", { name: "How was the workshop?" })
  ).toBeVisible()
  await user.click(screen.getByRole("button", { name: "Edit question 1" }))
  const editor = screen.getByRole("region", { name: "Edit question" })
  const prompt = within(editor).getByRole("textbox", { name: "Question" })
  await user.clear(prompt)
  await user.type(prompt, "How useful was the workshop?")
  await user.click(
    within(editor).getByRole("button", { name: "Update question" })
  )
  expect(submitted).toHaveLength(0)

  await user.click(screen.getByRole("tab", { name: "Summary" }))
  await user.click(manage)
  expect(
    screen.getByRole("heading", { name: "How useful was the workshop?" })
  ).toBeVisible()
  await user.click(screen.getByRole("button", { name: "Save questions" }))
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "Please try again."
  )
  await user.click(screen.getByRole("button", { name: "Save questions" }))
  await waitFor(() =>
    expect(
      screen.queryByRole("button", { name: "Save questions" })
    ).not.toBeInTheDocument()
  )
  expect(submitted[1]).toEqual([
    { ...event.feedback_questions[0], prompt: "How useful was the workshop?" },
    event.feedback_questions[1],
  ])
})

it("submits a numeric event rating through the participant form", async () => {
  authenticate(["activities.read", "registrations.create"])
  let submission: unknown
  server.use(
    http.get(`${origin}/me/onboarding-status`, () =>
      HttpResponse.json({ data: null })
    ),
    http.get(`${origin}/events/${event.id}/volunteer-view`, () =>
      HttpResponse.json({
        data: {
          ...event,
          current_user_registration_status: "REGISTERED",
          current_user_attendance_status: "PRESENT",
          current_user_feedback: submission ?? null,
        },
      })
    ),
    http.put(
      `${origin}/events/${event.id}/feedback/me`,
      async ({ request }) => {
        submission = await request.json()
        return HttpResponse.json({
          data: {
            ...(submission as object),
            submitted_at: "2026-11-10T12:10:00Z",
          },
        })
      }
    )
  )
  const user = userEvent.setup()
  renderWithProviders(<VolunteerEventFeedbackPage eventId={event.id} />)

  const form = await screen.findByRole("region", { name: "Event feedback" })
  const rating = await within(form).findByRole("radio", {
    name: "10 out of 10",
  })
  await user.click(rating)
  expect(rating).toBeChecked()
  await user.click(
    within(form).getByRole("button", { name: "Submit feedback" })
  )
  expect(
    await screen.findByRole("heading", { name: "Your submitted feedback" })
  ).toBeVisible()
  expect(screen.getByText("10 / 10")).toBeVisible()
  expect(submission).toMatchObject({ custom_answers: { rating: 10 } })
})

it.each([
  {
    action: "CHECK_IN",
    startOffset: 60,
    checkedIn: false,
    message: /Attendance scanning opens at/,
    canCheckOut: false,
  },
  {
    action: "CHECK_OUT",
    startOffset: 60,
    checkedIn: false,
    message: /Attendance scanning opens at/,
    canCheckOut: false,
  },
  {
    action: "CHECK_OUT",
    startOffset: -30,
    checkedIn: false,
    message: /Use the check-in QR code for this session first/,
    canCheckOut: false,
  },
  {
    action: "CHECK_OUT",
    startOffset: -30,
    checkedIn: true,
    message: /Check-in recorded at/,
    canCheckOut: true,
  },
  {
    action: "CHECK_OUT",
    startOffset: -300,
    checkedIn: true,
    message: /Ask the event coordinator for help if you missed check-out/,
    canCheckOut: false,
  },
])(
  "shows $action guidance with session start offset $startOffset and checkedIn $checkedIn",
  async ({ action, startOffset, checkedIn, message, canCheckOut }) => {
    authenticate(["activities.read", "registrations.create"])
    const eventId = "c981459d-2e4c-436e-9d2a-c84eccb37954"
    const sessionId = "e233b72c-3159-4422-a203-a5ec90ed233c"
    const startsAt = new Date(Date.now() + startOffset * 60_000).toISOString()
    const endsAt = new Date(
      Date.now() + (startOffset + 60) * 60_000
    ).toISOString()
    const attendanceToken = encodeAttendanceQrPayload(
      JSON.stringify({
        type: "VMIS_EVENT_ATTENDANCE",
        version: 1,
        event_id: eventId,
        session_id: sessionId,
        action,
      })
    )

    server.use(
      http.get(`${origin}/me/onboarding-status`, () =>
        HttpResponse.json({ data: null })
      ),
      http.get(`${origin}/events/${eventId}/volunteer-view`, () =>
        HttpResponse.json({
          data: {
            ...event,
            id: eventId,
            status: "OPEN",
            end_at: endsAt,
            current_user_registration_status: "REGISTERED",
            sessions: [
              {
                id: sessionId,
                session_order: 1,
                session_date: startsAt.slice(0, 10),
                start_at: startsAt,
                end_at: endsAt,
                service_hours: 1,
              },
            ],
          },
        })
      ),
      http.get(`${origin}/events/${eventId}/attendance/status`, () =>
        HttpResponse.json({
          data: {
            check_in_at: checkedIn ? startsAt : null,
            check_out_at: null,
          },
        })
      )
    )

    renderWithProviders(
      <VolunteerEventDetailsPage
        eventId={eventId}
        attendanceToken={attendanceToken}
      />
    )

    expect(await screen.findByText(message)).toBeVisible()
    expect(screen.queryByRole("button", { name: "Check in" })).toBeNull()
    if (canCheckOut) {
      expect(screen.getByRole("button", { name: "Check out" })).toBeEnabled()
    } else {
      expect(screen.queryByRole("button", { name: "Check out" })).toBeNull()
    }
  }
)
