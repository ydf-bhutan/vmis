import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { expect, it } from "vitest"

import { setAccessToken } from "@/features/auth/lib/access-token"
import { EventsPage } from "@/features/events/pages/events-page"
import { server } from "@/tests/mocks/server"
import { renderWithProviders } from "@/tests/render"

const origin = "https://api.vmis.test/api/v1"
const upcoming = {
  created_by_user_id: "organizer",
  event_type_name: "Workshop",
  start_at: new Date(Date.now() + 86_400_000).toISOString(),
  timezone_name: "Asia/Thimphu",
  status: "OPEN",
  approval_status: "NOT_SUBMITTED",
  capacity: 10,
  registered_count: 0,
  participated_count: 0,
  service_hours: 2,
  has_protected_history: false,
}

it("keeps safe actions available and reflects the confirmed event lifecycle", async () => {
  setAccessToken("synthetic-access")
  let event = { ...upcoming, id: "editable", title: "Editable workshop" }
  let deleted = false
  const history = {
    ...upcoming,
    id: "protected",
    title: "Workshop with history",
    has_protected_history: true,
  }
  server.use(
    http.get(`${origin}/auth/me`, () =>
      HttpResponse.json({
        data: {
          id: "organizer",
          permissions: [
            "events.read",
            "events.update",
            "events.publish",
            "events.delete",
            "events.cancel",
          ],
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
    ),
    http.get(`${origin}/events/summary`, () =>
      HttpResponse.json({ data: { total: 2 } })
    ),
    http.get(`${origin}/events/submission-policy`, () =>
      HttpResponse.json({ data: { submission_mode: "DIRECT_PUBLISH" } })
    ),
    http.get(`${origin}/events`, () =>
      HttpResponse.json({
        data: deleted ? [history] : [event, history],
        meta: {
          page: 1,
          page_size: 20,
          total_items: deleted ? 1 : 2,
          total_pages: 1,
        },
      })
    ),
    http.post(`${origin}/events/editable/unpublish`, () => {
      event = { ...event, status: "DRAFT" }
      return HttpResponse.json({ data: event })
    }),
    http.post(`${origin}/events/editable/publish`, () => {
      event = { ...event, status: "OPEN" }
      return HttpResponse.json({ data: event })
    }),
    http.delete(`${origin}/events/editable`, () => {
      deleted = true
      return HttpResponse.json({ data: null })
    })
  )
  const user = userEvent.setup()
  renderWithProviders(<EventsPage />)

  await user.click(
    await screen.findByRole("button", {
      name: "Actions for Workshop with history",
    })
  )
  const menu = await screen.findByRole("menu")
  expect(
    within(menu).getByRole("menuitem", { name: "Edit event" })
  ).toHaveAttribute("href", "/dashboard/events/protected/edit")
  expect(
    within(menu).getByRole("menuitem", { name: "Cancel event" })
  ).toBeVisible()
  expect(
    within(menu).queryByRole("menuitem", { name: "Delete event" })
  ).toBeNull()
  expect(
    within(menu).queryByRole("menuitem", { name: "Unpublish event" })
  ).toBeNull()
  await user.keyboard("{Escape}")

  for (const [action, result] of [
    ["Unpublish event", "Draft"],
    ["Publish event", "Open"],
    ["Delete event", null],
  ] as const) {
    await user.click(
      screen.getByRole("button", { name: "Actions for Editable workshop" })
    )
    await user.click(await screen.findByRole("menuitem", { name: action }))
    const dialog = await screen.findByRole("alertdialog")
    await user.click(within(dialog).getByRole("button", { name: action }))
    if (result) {
      const row = screen.getByRole("row", { name: /Editable workshop/ })
      expect(await within(row).findByText(result)).toBeVisible()
    }
  }
  expect(
    await screen.findByRole("row", { name: /Workshop with history/ })
  ).toBeVisible()
  await waitFor(() =>
    expect(screen.queryByRole("row", { name: /Editable workshop/ })).toBeNull()
  )
})

it("applies inline filters immediately and clears them", async () => {
  setAccessToken("synthetic-access")
  const requests: URL[] = []
  server.use(
    http.get(`${origin}/auth/me`, () =>
      HttpResponse.json({
        data: { id: "organizer", permissions: ["events.read"] },
      })
    ),
    http.get(`${origin}/events/options`, () =>
      HttpResponse.json({
        data: {
          event_types: [
            { id: "type-1", name: "Workshop" },
            { id: "type-2", name: "Forum" },
          ],
          skills: [],
          focus_areas: [],
          sdgs: [],
          gnh_pillars: [],
        },
      })
    ),
    http.get(`${origin}/events/summary`, () =>
      HttpResponse.json({ data: { total: 1 } })
    ),
    http.get(`${origin}/events`, ({ request }) => {
      requests.push(new URL(request.url))
      return HttpResponse.json({
        data: [{ ...upcoming, id: "event", title: "Example event" }],
        meta: { page: 1, page_size: 20, total_items: 1, total_pages: 1 },
      })
    })
  )
  const user = userEvent.setup()
  renderWithProviders(<EventsPage />)
  await screen.findByText("Example event")
  await user.click(screen.getByRole("button", { name: /Filters/ }))
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument()
  await user.click(screen.getByRole("button", { name: "Event type" }))
  await user.click(
    await screen.findByRole("menuitemcheckbox", { name: "Workshop" })
  )
  await waitFor(() =>
    expect(requests.at(-1)?.searchParams.getAll("event_type_ids")).toContain(
      "type-1"
    )
  )
  if (!screen.queryByRole("menuitemcheckbox", { name: "Forum" })) {
    await user.click(screen.getByRole("button", { name: "Event type" }))
  }
  await user.click(await screen.findByRole("menuitemcheckbox", { name: "Forum" }))
  await waitFor(() =>
    expect(requests.at(-1)?.searchParams.getAll("event_type_ids")).toEqual([
      "type-1",
      "type-2",
    ])
  )
  await user.click(screen.getByRole("button", { name: "Clear filters" }))
  await waitFor(() =>
    expect(requests.at(-1)?.searchParams.has("event_type_ids")).toBe(false)
  )
})
