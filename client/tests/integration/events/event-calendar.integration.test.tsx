import { screen, waitFor, within } from "@testing-library/react"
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

it("shows the month as a timeline or a list of days", async () => {
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    }
  )
  setAccessToken("synthetic-access")
  const monthStart = Temporal.Now.plainDateISO("Asia/Thimphu").with({ day: 1 })
  const at = (day: number, hour: number) =>
    monthStart
      .add({ days: day - 1 })
      .toZonedDateTime({ timeZone: "Asia/Thimphu", plainTime: { hour } })
      .toInstant()
      .toString()
  const ranges: string[] = []
  server.use(
    http.get(`${origin}/auth/me`, () =>
      HttpResponse.json({
        data: { id: "organizer", permissions: ["events.read"] },
      })
    ),
    http.get(`${origin}/events/calendar`, ({ request }) => {
      ranges.push(new URL(request.url).searchParams.get("range_start") ?? "")
      return HttpResponse.json({
        data: [
          {
            id: "camp",
            title: "Tree planting camp",
            event_type_name: "Environment",
            venue_name: "Paro",
            start_at: at(2, 9),
            end_at: at(4, 17),
            status: "OPEN",
          },
          {
            id: "talk",
            title: "Cancelled talk",
            event_type_name: "Talk",
            venue_name: null,
            start_at: at(3, 14),
            end_at: at(3, 15),
            status: "CANCELLED",
          },
        ],
      })
    })
  )
  const user = userEvent.setup()
  renderWithProviders(<EventCalendar />)
  await screen.findByRole("tab", { name: "Timeline" })

  await user.click(screen.getByRole("tab", { name: "Timeline" }))
  const timeline = await screen.findByRole("table", { name: "Event timeline" })
  const rows = within(timeline).getAllByRole("rowheader")
  // Sorted by start; each row links to the event and names its dates.
  expect(rows.map((row) => within(row).getByRole("link").textContent)).toEqual([
    "Tree planting camp",
    "Cancelled talk",
  ])
  expect(rows[0]).toHaveTextContent("09:00 –")
  // The month view asks for the whole month.
  expect(ranges.at(-1)).toBe(
    monthStart.toZonedDateTime("Asia/Thimphu").toInstant().toString()
  )

  await user.click(screen.getByRole("tab", { name: "List" }))
  const camp = await screen.findByRole("link", { name: /Tree planting camp/ })
  expect(camp).toHaveAttribute("href", "/dashboard/events/camp")
  expect(camp).toHaveTextContent(/until/)
  expect(camp).toHaveTextContent("Environment · Paro")
  expect(
    screen.getByRole("link", { name: /Cancelled talk/ })
  ).toHaveTextContent("Cancelled")
})
