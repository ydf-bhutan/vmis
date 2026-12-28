import { screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { describe, expect, it, vi } from "vitest"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { VolunteerEventsPage } from "@/features/events/pages/volunteer-events-page"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"

vi.mock("next/navigation", async (importOriginal) => ({
  ...(await importOriginal<typeof import("next/navigation")>()),
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
}))

const origin = "https://api.vmis.test"
const now = Date.now()
const day = 24 * 60 * 60 * 1000
const opportunity = {
  id: "event-1",
  title: "Community Cleanup",
  description: "Help restore the park",
  event_type_name: "Service",
  start_at: new Date(now + 2 * day).toISOString(),
  end_at: new Date(now + 2 * day + 3 * 60 * 60 * 1000).toISOString(),
  registration_closes_at: new Date(now + day).toISOString(),
  participation_format: "IN_PERSON",
  venue_name: "City Park",
  capacity: 20,
  registered_count: 3,
  current_user_registered: false,
  is_saved: false,
  audience_matches: true,
  status: "OPEN",
  audience_scope: "ALL_VOLUNTEERS",
  timezone_name: "Asia/Thimphu",
  banner_image: null,
}

function identity() {
  setAccessToken("synthetic-access")
  server.use(
    http.get(`${origin}/api/v1/auth/me`, () =>
      HttpResponse.json({
        data: {
          id: "volunteer-1",
          permissions: ["activities.read", "registrations.create"],
        },
      })
    )
  )
}

function page(data: unknown[]) {
  return HttpResponse.json({
    data,
    meta: { page: 1, page_size: 12, total: data.length, has_next: false },
  })
}

describe("volunteer event discovery and registration", () => {
  it("submits registration and refreshes the event card from server state", async () => {
    identity()
    let registered = false
    let authorization: string | null = null
    server.use(
      http.get(`${origin}/api/v1/me/onboarding-status`, () =>
        HttpResponse.json({
          data: {
            volunteer: {
              eligible_for_participation: true,
              blocking_reasons: [],
            },
          },
        })
      ),
      http.get(`${origin}/api/v1/events/opportunities`, () =>
        page([{ ...opportunity, current_user_registered: registered }])
      ),
      http.post(
        `${origin}/api/v1/events/event-1/registrations`,
        ({ request }) => {
          authorization = request.headers.get("authorization")
          registered = true
          return HttpResponse.json({
            data: {
              id: "registration-1",
              event_id: "event-1",
              status: "REGISTERED",
            },
          })
        }
      )
    )
    renderWithProviders(<VolunteerEventsPage />)

    expect(
      await screen.findByRole("heading", { name: "Community Cleanup" })
    ).toBeVisible()
    await userEvent
      .setup()
      .click(screen.getByRole("button", { name: "Participate" }))
    await waitFor(() => expect(registered).toBe(true))
    expect(authorization).toBe("Bearer synthetic-access")
    expect(await screen.findByText("Registered")).toBeVisible()
    expect(
      screen.queryByRole("button", { name: "Participate" })
    ).not.toBeInTheDocument()
  })

  it("does not offer registration when the server says the audience does not match", async () => {
    identity()
    server.use(
      http.get(`${origin}/api/v1/events/opportunities`, () =>
        page([{ ...opportunity, audience_matches: false }])
      )
    )
    renderWithProviders(<VolunteerEventsPage />)

    expect(await screen.findByText("Registration restricted")).toBeVisible()
    expect(
      screen.queryByRole("button", { name: "Participate" })
    ).not.toBeInTheDocument()
  })

  it("saves an opportunity and finds it through the saved view", async () => {
    identity()
    let saved = false
    let savedViewRequests = 0
    server.use(
      http.get(`${origin}/api/v1/events/opportunities`, () =>
        page([{ ...opportunity, is_saved: saved }])
      ),
      http.post(`${origin}/api/v1/events/event-1/saved`, () => {
        saved = true
        return HttpResponse.json({ data: null })
      }),
      http.get(`${origin}/api/v1/events/saved`, () => {
        savedViewRequests += 1
        return page(saved ? [{ ...opportunity, is_saved: true }] : [])
      })
    )
    renderWithProviders(<VolunteerEventsPage />)

    await userEvent
      .setup()
      .click(await screen.findByRole("button", { name: "Save event" }))
    expect(
      await screen.findByRole("button", { name: "Remove saved event" })
    ).toBeVisible()
    await userEvent.setup().click(screen.getByRole("tab", { name: "Saved" }))
    expect(
      await screen.findByRole("heading", { name: "Community Cleanup" })
    ).toBeVisible()
    expect(savedViewRequests).toBeGreaterThan(0)
  })

  it("shows an API error and recovers through Retry", async () => {
    identity()
    let calls = 0
    server.use(
      http.get(`${origin}/api/v1/events/opportunities`, () => {
        calls += 1
        return calls === 1
          ? HttpResponse.json({ detail: "Events unavailable" }, { status: 503 })
          : page([opportunity])
      })
    )
    renderWithProviders(<VolunteerEventsPage />)

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Events unavailable"
    )
    await userEvent.setup().click(screen.getByRole("button", { name: "Retry" }))
    expect(
      await screen.findByRole("heading", { name: "Community Cleanup" })
    ).toBeVisible()
    expect(calls).toBe(2)
  })
})
