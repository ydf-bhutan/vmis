import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { beforeEach, expect, it, vi } from "vitest"

import { setAccessToken } from "@/features/auth/lib/access-token"
import { EventParticipantsPage } from "@/features/events/pages/event-participants-page"
import { EventReportsPage } from "@/features/events/pages/event-reports-page"
import { EventsPage } from "@/features/events/pages/events-page"
import { server } from "@/tests/mocks/server"
import { renderWithProviders } from "@/tests/render"

vi.mock("next/navigation", async (importOriginal) => ({
  ...(await importOriginal<typeof import("next/navigation")>()),
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
}))

const origin = "https://api.vmis.test/api/v1"
const empty = {
  data: [],
  meta: { page: 1, page_size: 20, total_items: 0, total_pages: 0 },
}

beforeEach(() => {
  setAccessToken("synthetic-access")
  server.use(
    http.get(`${origin}/auth/me`, () =>
      HttpResponse.json({
        data: {
          id: "organizer",
          permissions: ["events.read", "registrations.read"],
        },
      })
    ),
    http.get(`${origin}/events/options`, () =>
      HttpResponse.json({
        data: {
          event_types: [],
          skills: [],
          focus_areas: [],
          sdgs: [],
          gnh_pillars: [],
        },
      })
    )
  )
})

it("counts events for Manage Events without filtering them", async () => {
  const lists: URL[] = []
  const summaries: URL[] = []
  server.use(
    http.get(`${origin}/events/summary`, ({ request }) => {
      summaries.push(new URL(request.url))
      return HttpResponse.json({
        data: {
          total: 9,
          open: 4,
          full: 0,
          awaiting_approval: 2,
          completed: 3,
          cancelled: 0,
          attendance_to_review: 7,
        },
      })
    }),
    http.get(`${origin}/events`, ({ request }) => {
      lists.push(new URL(request.url))
      return HttpResponse.json(empty)
    })
  )
  renderWithProviders(<EventsPage />)
  const cards = within(
    await screen.findByRole("region", { name: "Event counts" })
  )
  await waitFor(() =>
    expect(
      cards.getAllByRole("definition").map((number) => number.textContent)
    ).toEqual(["2", "7", "4", "3"])
  )
  expect(cards.queryByRole("button")).toBeNull()
  expect(lists.every((url) => !url.searchParams.has("status"))).toBe(true)
  expect(summaries.every((url) => !url.searchParams.has("status"))).toBe(true)
})

it("keeps event reports usable when the counts fail", async () => {
  const lists: URL[] = []
  const summaries: URL[] = []
  server.use(
    http.get(`${origin}/events/reports/summary`, ({ request }) => {
      summaries.push(new URL(request.url))
      return HttpResponse.json({ detail: "Unavailable" }, { status: 400 })
    }),
    http.get(`${origin}/events/reports`, ({ request }) => {
      lists.push(new URL(request.url))
      return HttpResponse.json(empty)
    })
  )
  const user = userEvent.setup()
  renderWithProviders(<EventReportsPage />)
  const cards = within(
    await screen.findByRole("region", { name: "Event reports by status" })
  )
  await waitFor(() => expect(cards.getAllByText("—")).toHaveLength(4))
  expect(cards.queryByRole("button")).toBeNull()

  await user.type(screen.getByLabelText("Search event reports"), "tree")
  await waitFor(() =>
    expect(lists.at(-1)?.searchParams.get("search")).toBe("tree")
  )
  expect(summaries.every((url) => !url.searchParams.get("search"))).toBe(true)
})

it("counts the attendance of one day", async () => {
  const lists: URL[] = []
  const event = {
    id: "event",
    title: "Tree planting",
    status: "COMPLETED",
    start_at: "2026-12-01T03:00:00Z",
    end_at: "2026-12-01T06:00:00Z",
    timezone_name: "Asia/Thimphu",
    registered_count: 3,
    sessions: [
      {
        id: "day",
        session_order: 1,
        session_date: "2026-12-01",
        start_at: "2026-12-01T03:00:00Z",
        end_at: "2026-12-01T06:00:00Z",
        service_hours: 3,
      },
    ],
    attachments: [],
  }
  server.use(
    http.get(`${origin}/events/event`, () =>
      HttpResponse.json({ data: event })
    ),
    http.get(`${origin}/events/event/participants/attendance-summary`, () =>
      HttpResponse.json({
        data: {
          session_id: "day",
          registered_count: 3,
          present_count: 1,
          absent_count: 0,
          not_marked_count: 0,
          review_count: 2,
        },
      })
    ),
    http.get(`${origin}/events/event/participants`, ({ request }) => {
      lists.push(new URL(request.url))
      return HttpResponse.json(empty)
    })
  )
  renderWithProviders(<EventParticipantsPage eventId="event" />)
  const cards = within(
    await screen.findByRole("region", { name: "Attendance for the day" })
  )
  expect(await screen.findByText(/3 registered volunteers/)).toBeInTheDocument()
  await waitFor(() =>
    expect(
      cards.getAllByRole("definition").map((number) => number.textContent)
    ).toEqual(["2", "0", "1", "0"])
  )
  expect(cards.queryByRole("button")).toBeNull()
  expect(lists.length).toBeGreaterThan(0)
})
