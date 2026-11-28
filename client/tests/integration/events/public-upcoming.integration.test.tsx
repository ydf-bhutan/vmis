import { screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { expect, it, vi } from "vitest"

import { UpcomingEventsSection } from "@/features/landing/components/upcoming-events-section"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"

vi.mock("@/features/users/hooks/use-current-user", () => ({
  useCurrentUser: () => ({ data: undefined, isError: true }),
}))

const event = {
  id: "6fbc75a5-55a6-4c8f-89a4-3d788c01ac08",
  title: "Community learning session",
  event_type_name: "Volunteer training",
  start_at: "2026-11-25T03:00:00Z",
  end_at: "2026-11-25T11:00:00Z",
  registration_closes_at: "2026-11-24T11:00:00Z",
  timezone_name: "Asia/Thimphu",
  participation_format: "VIRTUAL",
}

it("shows event schedules to visitors, loads more, and links to sign-in with the event selected", async () => {
  server.use(
    http.get("*/api/v1/public/events", ({ request }) => {
      expect(request.headers.has("Authorization")).toBe(false)
      const params = new URL(request.url).searchParams
      const page = Number(params.get("page"))
      expect(params.get("page_size")).toBe("3")
      return HttpResponse.json({
        success: true,
        data:
          page === 1
            ? [event]
            : [
                {
                  ...event,
                  id: "bf7193af-4b02-4c4e-8e33-293f913e3c8c",
                  title: "Youth leadership workshop",
                },
              ],
        meta: { page, has_next: page === 1 },
      })
    })
  )
  renderWithProviders(<UpcomingEventsSection />)
  const action = await screen.findByRole("button", {
    name: "Sign in to participate: Community learning session",
  })
  const login = new URL(action.getAttribute("href")!, "https://vmis.invalid")
  expect(login.pathname).toBe("/login")
  expect(login.searchParams.get("next")).toBe(
    `/dashboard/volunteer-events/${event.id}`
  )
  expect(screen.getByText("Online")).toBeVisible()
  expect(screen.getByText("Register by", { exact: false })).toBeVisible()
  await userEvent.click(
    screen.getByRole("button", { name: "Show more events" })
  )
  expect(await screen.findByText("Youth leadership workshop")).toBeVisible()
  expect(screen.getByText(event.title)).toBeVisible()
})
