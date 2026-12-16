import { screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { describe, expect, it } from "vitest"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { NotificationsPage } from "@/features/notifications/pages/notifications-page"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"

const origin = "https://api.vmis.test"
const message = {
  id: "notice-1",
  message_id: "message-1",
  type: "WORKFLOW",
  category: "WORKFLOW",
  title: "Review requested",
  body: "<strong>Read the update</strong>",
  action_path: "https://other.example.test/unsafe",
  read_at: null as string | null,
  created_at: "2026-10-20T10:00:00Z",
}

function identity() {
  setAccessToken("synthetic-access")
  server.use(
    http.get(`${origin}/api/v1/auth/me`, () =>
      HttpResponse.json({ data: { id: "actor-1", permissions: [] } })
    )
  )
}

describe("notification inbox with API and query state", () => {
  it("renders plain text, blocks an external action, and refreshes after marking read", async () => {
    identity()
    let readAt: string | null = null
    let updateBody: unknown
    server.use(
      http.get(`${origin}/api/v1/me/notifications/unread-count`, () =>
        HttpResponse.json({ data: { count: readAt ? 0 : 1 } })
      ),
      http.get(`${origin}/api/v1/me/notifications`, () =>
        HttpResponse.json({
          data: [{ ...message, read_at: readAt }],
          meta: { next_cursor: null, has_more: false, limit: 20 },
        })
      ),
      http.patch(
        `${origin}/api/v1/me/notifications/notice-1/read`,
        async ({ request }) => {
          updateBody = await request.json()
          readAt = "2026-10-23T00:00:00Z"
          return HttpResponse.json({ data: null })
        }
      )
    )
    renderWithProviders(<NotificationsPage />)

    expect(await screen.findByText("Review requested")).toBeVisible()
    expect(screen.getByText("<strong>Read the update</strong>")).toBeVisible()
    expect(
      screen.queryByRole("link", { name: "View details" })
    ).not.toBeInTheDocument()
    expect(await screen.findByRole("tab", { name: "Unread (1)" })).toBeVisible()

    const user = userEvent.setup()
    const rowActions = () =>
      screen.getByRole("button", { name: "Actions for Review requested" })
    await user.click(rowActions())
    await user.click(
      await screen.findByRole("menuitem", { name: "Mark as read" })
    )
    await waitFor(() => expect(updateBody).toEqual({ is_read: true }))
    expect(await screen.findByRole("tab", { name: "Unread" })).toBeVisible()
    await user.click(rowActions())
    expect(
      await screen.findByRole("menuitem", { name: "Mark as unread" })
    ).toBeEnabled()
  })

  it("loads another cursor page and applies the unread filter", async () => {
    identity()
    const queries: string[] = []
    server.use(
      http.get(`${origin}/api/v1/me/notifications/unread-count`, () =>
        HttpResponse.json({ data: { count: 2 } })
      ),
      http.get(`${origin}/api/v1/me/notifications`, ({ request }) => {
        const query = new URL(request.url).searchParams
        queries.push(query.toString())
        const cursor = query.get("cursor")
        return HttpResponse.json({
          data: cursor
            ? [{ ...message, id: "notice-2", title: "Second update" }]
            : [message],
          meta: {
            next_cursor: cursor ? null : "next-page",
            has_more: !cursor,
            limit: 20,
          },
        })
      })
    )
    renderWithProviders(<NotificationsPage />)
    expect(await screen.findByText("Review requested")).toBeVisible()
    await userEvent
      .setup()
      .click(screen.getByRole("button", { name: "Load more" }))
    expect(await screen.findByText("Second update")).toBeVisible()
    expect(queries.some((value) => value.includes("cursor=next-page"))).toBe(
      true
    )

    await userEvent
      .setup()
      .click(await screen.findByRole("tab", { name: "Unread (2)" }))
    await waitFor(() =>
      expect(queries.some((value) => value.includes("unread_only=true"))).toBe(
        true
      )
    )
    const requestCount = queries.length
    const refresh = screen.getByRole("button", {
      name: "Refresh notifications",
    })
    await waitFor(() => expect(refresh).toBeEnabled())
    await userEvent.setup().click(refresh)
    await waitFor(() => expect(queries).toHaveLength(requestCount + 1))
    expect(queries.at(-1)).toContain("unread_only=true")
  })

  it("retries an inbox failure without losing the page", async () => {
    identity()
    let requests = 0
    server.use(
      http.get(`${origin}/api/v1/me/notifications/unread-count`, () =>
        HttpResponse.json({ data: { count: 0 } })
      ),
      http.get(`${origin}/api/v1/me/notifications`, () => {
        requests += 1
        return requests === 1
          ? HttpResponse.json({ detail: "Inbox unavailable" }, { status: 403 })
          : HttpResponse.json({
              data: [message],
              meta: { next_cursor: null, has_more: false, limit: 20 },
            })
      })
    )
    renderWithProviders(<NotificationsPage />)
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Inbox unavailable"
    )
    await userEvent.setup().click(screen.getByRole("button", { name: "Retry" }))
    expect(await screen.findByText("Review requested")).toBeVisible()
    expect(requests).toBe(2)
  })

  it("loads preferences on demand and refreshes a changed channel", async () => {
    identity()
    let inApp = false
    let updateBody: unknown
    let preferenceReads = 0
    server.use(
      http.get(`${origin}/api/v1/me/notifications/unread-count`, () =>
        HttpResponse.json({ data: { count: 0 } })
      ),
      http.get(`${origin}/api/v1/me/notifications`, () =>
        HttpResponse.json({
          data: [],
          meta: { next_cursor: null, has_more: false, limit: 20 },
        })
      ),
      http.get(`${origin}/api/v1/me/notification-preferences`, () => {
        preferenceReads += 1
        return HttpResponse.json({
          data: [{ category: "EVENT", in_app: inApp, email: true }],
        })
      }),
      http.put(
        `${origin}/api/v1/me/notification-preferences/EVENT`,
        async ({ request }) => {
          updateBody = await request.json()
          inApp = true
          return HttpResponse.json({ data: null })
        }
      )
    )
    renderWithProviders(<NotificationsPage />)
    expect(await screen.findByText(/caught up/i)).toBeVisible()
    expect(preferenceReads).toBe(0)

    const user = userEvent.setup()
    await user.click(screen.getByRole("button", { name: "Options" }))
    await user.click(
      await screen.findByRole("menuitem", { name: "Preferences" })
    )
    expect(await screen.findByText("Notification preferences")).toBeVisible()
    await waitFor(() => expect(preferenceReads).toBeGreaterThan(0))
    const channels = screen.getAllByRole("switch")
    expect(channels.map((node) => node.getAttribute("aria-label"))).toEqual([
      "In-app notifications for Events",
      "Email notifications for Events",
    ])
    const channel = channels[0]
    expect(channel).not.toBeChecked()
    await userEvent.setup().click(channel)
    await waitFor(() =>
      expect(updateBody).toEqual({ in_app: true, email: true })
    )
    await waitFor(() => expect(preferenceReads).toBeGreaterThan(1))
    expect(channel).toBeChecked()
  })
})
