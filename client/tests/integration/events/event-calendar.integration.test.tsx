import { screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { expect, it, vi } from "vitest"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { EventCalendar } from "@/features/events/components/event-calendar"
import { server } from "@/tests/mocks/server"
import { renderWithProviders } from "@/tests/render"

const push = vi.hoisted(() => vi.fn())
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }))
const origin = "https://api.vmis.test/api/v1"

it("loads the visible range and filters the event grid and daily agenda together", async () => {
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    }
  )
  setAccessToken("synthetic-access")
  const today = Temporal.Now.plainDateISO("Asia/Thimphu")
  const start = today
    .toZonedDateTime("Asia/Thimphu")
    .add({ hours: 10 })
    .toInstant()
  let visibleRange: [number, number] | undefined
  server.use(
    http.get(`${origin}/auth/me`, () =>
      HttpResponse.json({
        data: {
          id: "organizer",
          permissions: ["events.read", "events.create"],
        },
      })
    ),
    http.get(`${origin}/events/calendar`, ({ request }) => {
      const params = new URL(request.url).searchParams
      visibleRange = [
        Date.parse(params.get("range_start") ?? ""),
        Date.parse(params.get("range_end") ?? ""),
      ]
      return HttpResponse.json({
        data: [
          {
            id: "workshop",
            title: "Community Workshop",
            event_type_name: "Workshop",
            venue_name: "<p>Community Hall</p>",
            start_at: start.toString(),
            end_at: start.add({ hours: 1 }).toString(),
            status: "OPEN",
          },
        ],
      })
    })
  )
  const user = userEvent.setup()
  renderWithProviders(<EventCalendar />)

  expect(
    await screen.findByRole("link", { name: "Community Workshop" })
  ).toHaveAttribute("href", "/dashboard/events/workshop")
  expect(visibleRange?.[0]).toBeLessThan(start.epochMilliseconds)
  expect(visibleRange?.[1]).toBeGreaterThan(start.epochMilliseconds)
  expect(screen.getByRole("button", { name: /^Add event$/ })).toHaveAttribute(
    "href",
    "/dashboard/events/new"
  )

  const search = screen.getByRole("textbox", { name: "Search calendar events" })
  await user.type(search, "unmatched")
  await waitFor(() =>
    expect(screen.queryByText("Community Workshop")).toBeNull()
  )
  expect(screen.getByText("No events scheduled for this date.")).toBeVisible()

  await user.clear(search)
  await user.type(search, "Community Hall")
  expect(
    await screen.findByRole("link", { name: "Community Workshop" })
  ).toBeVisible()

  const firstRange = visibleRange
  await user.click(screen.getByRole("button", { name: "Next period" }))
  await waitFor(() =>
    expect(visibleRange?.[0]).toBeGreaterThan(firstRange?.[0] ?? 0)
  )
  expect(
    screen.getByRole("button", { name: "Add event on this date" })
  ).toHaveAttribute(
    "href",
    `/dashboard/events/new?start_date=${today.add({ months: 1 }).toString()}`
  )
})
