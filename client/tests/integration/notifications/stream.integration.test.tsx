import { act, cleanup, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { NotificationBell } from "@/features/notifications/components/notification-bell"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"

const origin = "https://api.vmis.test"
const encoder = new TextEncoder()

type Connection = {
  token: string | null
  signal: AbortSignal
  send: (text: string) => void
}

let connections: Connection[]
let notices: { title: string; created_at: string }[]
let unread: number
let refreshes: number
let profileLoads: number
let readAllBody: unknown

function add(title: string, minute: number) {
  notices.unshift({ title, created_at: `2026-10-20T10:0${minute}:00.123456Z` })
  unread += 1
}

beforeEach(() => {
  connections = []
  notices = []
  unread = 0
  refreshes = 0
  profileLoads = 0
  readAllBody = undefined
  setAccessToken("first-access")
  server.use(
    http.get(`${origin}/api/v1/auth/me`, () => {
      profileLoads += 1
      return HttpResponse.json({ data: { id: "actor-1", permissions: [] } })
    }),
    http.post(`${origin}/api/v1/auth/refresh`, () => {
      refreshes += 1
      return HttpResponse.json({
        data: { access_token: "second-access", token_type: "bearer" },
      })
    }),
    http.get(`${origin}/api/v1/me/notifications/unread-count`, () =>
      HttpResponse.json({ data: { count: unread } })
    ),
    http.get(`${origin}/api/v1/me/notifications`, () =>
      HttpResponse.json({
        data: notices.map((notice) => ({
          id: notice.title,
          message_id: notice.title,
          type: "EVENT",
          category: "EVENT",
          body: "Details",
          action_path: "/dashboard",
          read_at: null,
          ...notice,
        })),
        meta: { next_cursor: null, has_more: false, limit: 5 },
      })
    ),
    http.post(
      `${origin}/api/v1/me/notifications/read-all`,
      async ({ request }) => {
        readAllBody = await request.json()
        unread = 0
        return HttpResponse.json({ data: { updated: 1 } })
      }
    )
  )
  // MSW cannot abort a response that is still streaming, so serve only this one here.
  const request = globalThis.fetch
  vi.stubGlobal("fetch", (input: RequestInfo | URL, init?: RequestInit) =>
    String(input) === `${origin}/api/v1/me/notifications/stream`
      ? Promise.resolve(openStream(init))
      : request(input, init)
  )
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

function openStream(init?: RequestInit) {
  const signal = init!.signal!
  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      signal.addEventListener("abort", () => controller.error(signal.reason))
      connections.push({
        token: new Headers(init?.headers).get("authorization"),
        signal,
        send: (text) => controller.enqueue(encoder.encode(text)),
      })
      controller.enqueue(encoder.encode("event: connected\ndata: {}\n\n"))
    },
  })
  return new Response(body, {
    headers: { "Content-Type": "text/event-stream" },
  })
}

const bell = (count: number) =>
  screen.findByRole("button", {
    name: count ? `Notifications, ${count} unread` : "Notifications",
  })

async function connected(total: number) {
  await waitFor(() => expect(connections).toHaveLength(total))
  return connections[total - 1]
}

describe("live notification updates", () => {
  it("shows a new notification in the count and the open list", async () => {
    renderWithProviders(<NotificationBell />)
    const stream = await connected(1)
    await userEvent.click(await bell(0))
    expect(await screen.findByText(/caught up/i)).toBeVisible()

    add("Event moved", 1)
    // A hint can arrive in pieces.
    stream.send("event: notifications.ch")
    stream.send("anged\r\ndata: {}\r\n\r\n")

    expect(await screen.findByText("Event moved")).toBeVisible()
    expect(await screen.findByText("1")).toBeInTheDocument()
  })

  it("renews an expired session and connects again", async () => {
    renderWithProviders(<NotificationBell />)
    const stream = await connected(1)
    expect(stream.token).toBe("Bearer first-access")
    stream.send("event: session-expired\ndata: {}\n\n")
    expect((await connected(2)).token).toBe("Bearer second-access")
    expect(refreshes).toBe(1)
  })

  it("replaces a silent connection but keeps one with heartbeats", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    renderWithProviders(<NotificationBell />)
    const stream = await connected(1)
    for (let i = 0; i < 4; i += 1) {
      await act(() => vi.advanceTimersByTimeAsync(20_000))
      stream.send(": heartbeat\n\n")
      await act(() => vi.advanceTimersByTimeAsync(100))
    }
    expect(connections).toHaveLength(1)

    const loads = profileLoads
    await act(() => vi.advanceTimersByTimeAsync(36_000))
    expect(stream.signal.aborted).toBe(true)
    await act(() => vi.advanceTimersByTimeAsync(13_000))
    await connected(2)
    // A role change may have been missed in between.
    for (let i = 0; i < 4; i += 1) {
      await act(() => vi.advanceTimersByTimeAsync(16_000))
      connections[1].send(": heartbeat\n\n")
    }
    await waitFor(() => expect(profileLoads).toBe(loads + 1))
  })

  it("reloads the profile only for news about the account", async () => {
    renderWithProviders(<NotificationBell />)
    const stream = await connected(1)
    const before = profileLoads
    const hint = (account: boolean) =>
      `event: notifications.changed\ndata: {"account":${account},"spread":20}\n\n`

    add("Event moved", 1)
    stream.send(hint(false))
    await bell(1)
    expect(profileLoads).toBe(before)

    add("You are now a coordinator", 2)
    stream.send(hint(true))
    await bell(2)
    await waitFor(() => expect(profileLoads).toBe(before + 1))
  })

  it("closes the connection when the bell is removed", async () => {
    const { unmount } = renderWithProviders(<NotificationBell />)
    const stream = await connected(1)
    unmount()
    await waitFor(() => expect(stream.signal.aborted).toBe(true))
  })

  it("updates the open list when only polling finds a new notification", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    renderWithProviders(<NotificationBell />)
    const stream = await connected(1)
    await user.click(await bell(0))
    expect(await screen.findByText(/caught up/i)).toBeVisible()

    add("Found by polling", 1)
    for (let i = 0; i < 4; i += 1) {
      await act(() => vi.advanceTimersByTimeAsync(16_000))
      stream.send(": heartbeat\n\n")
    }
    expect(await screen.findByText("Found by polling")).toBeVisible()
    expect(connections).toHaveLength(1)
  })

  it("marks all read only up to the newest notification shown", async () => {
    add("Older", 1)
    add("Newest shown", 2)
    renderWithProviders(<NotificationBell />)
    await userEvent.click(await bell(2))
    expect(await screen.findByText("Newest shown")).toBeVisible()
    add("Not on screen yet", 3)
    await userEvent.click(
      screen.getByRole("button", { name: "Mark all notifications read" })
    )
    await waitFor(() =>
      expect(readAllBody).toEqual({ up_to: "2026-10-20T10:02:00.123456Z" })
    )
  })
})
