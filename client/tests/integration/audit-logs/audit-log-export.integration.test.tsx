import { screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw"
import { beforeEach, expect, it, vi } from "vitest"

import { downloadAuditLogs } from "@/features/audit-logs/lib/export-audit-logs"
import { AuditLogsPage } from "@/features/audit-logs/pages/audit-logs-page"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { server } from "@/tests/mocks/server"
import { renderWithProviders } from "@/tests/render"

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }))
vi.mock("@/features/audit-logs/lib/export-audit-logs", () => ({
  downloadAuditLogs: vi.fn(),
}))
const toastError = vi.hoisted(() => vi.fn())
vi.mock("sonner", async (original) => ({
  ...(await original<typeof import("sonner")>()),
  toast: { error: toastError },
}))

const origin = "https://api.vmis.test/api/v1"
const endpoint = `${origin}/admin/audit-logs`
const identity = {
  id: null,
  name: "Synthetic",
  email: null,
  type: "system",
  roles: [],
  scope: {},
  source_unavailable: null,
  live_user_url: null,
}

beforeEach(() => {
  vi.clearAllMocks()
  setAccessToken("synthetic-audit-export-token")
  server.use(
    http.get(`${origin}/auth/me`, () =>
      HttpResponse.json({
        data: {
          id: "audit-exporter",
          username: "audit-exporter",
          status: "ACTIVE",
          permissions: ["audit_logs.read", "audit_logs.export"],
        },
      })
    ),
    http.get(endpoint, () =>
      HttpResponse.json({
        data: [
          {
            id: "event-1",
            created_at: "2026-01-02T00:00:00Z",
            action: "SIGN_IN",
            entity_type: "user",
            entity_id: "target-1",
            actor: identity,
            target: identity,
            outcome: "succeeded",
            reason_code: null,
            correlation_id: null,
            changes: {},
          },
        ],
        meta: { page: 1, page_size: 20, total: 45, total_pages: 3 },
      })
    )
  )
})

async function exportMatching(search: string) {
  renderWithProviders(<AuditLogsPage />)
  await userEvent.type(
    await screen.findByRole("textbox", { name: "Search audit logs" }),
    search
  )
  const button = await screen.findByRole("button", { name: "Export CSV" })
  await waitFor(() => expect(button).toBeEnabled())
  await userEvent.click(button)
}

it("exports every match for the current filters instead of one page", async () => {
  let query: URLSearchParams | undefined
  server.use(
    http.get(`${endpoint}/export`, ({ request }) => {
      query = new URL(request.url).searchParams
      return new HttpResponse("csv", {
        headers: { "Content-Type": "text/csv" },
      })
    })
  )
  await exportMatching("staff")
  await waitFor(() => expect(downloadAuditLogs).toHaveBeenCalledOnce())
  expect(Object.fromEntries(query!)).toEqual({ search: "staff" })
})

it("explains an oversized export without downloading a partial file", async () => {
  const detail = "Export up to 10,000 audit events at a time."
  server.use(
    http.get(`${endpoint}/export`, () =>
      HttpResponse.json({ detail }, { status: 413 })
    )
  )
  await exportMatching("staff")
  await waitFor(() => expect(toastError).toHaveBeenCalledWith(detail))
  expect(downloadAuditLogs).not.toHaveBeenCalled()
})

it("filters by a person's name without permission to view accounts", async () => {
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    }
  )
  Element.prototype.scrollIntoView = vi.fn()
  let purpose: string | null = null
  let actorId: string | null = null
  server.use(
    http.get(`${origin}/lookups/users`, ({ request }) => {
      purpose = new URL(request.url).searchParams.get("for")
      return HttpResponse.json({
        data: [{ id: "person", name: "Pema Dorji", avatar_file_id: null }],
        meta: {
          page: 1,
          page_size: 20,
          total_items: 1,
          total_pages: 1,
          has_next: false,
          has_previous: false,
        },
      })
    }),
    http.get(endpoint, ({ request }) => {
      actorId = new URL(request.url).searchParams.get("actor_id")
      return HttpResponse.json({
        data: [],
        meta: { page: 1, page_size: 20, total_items: 0, total_pages: 0 },
      })
    })
  )
  const user = userEvent.setup()
  renderWithProviders(<AuditLogsPage />)
  // The first button only expands the toolbar on small screens.
  const triggers = await screen.findAllByRole("button", { name: "Filters" })
  await user.click(triggers.at(-1)!)
  await user.click(await screen.findByRole("combobox", { name: "Person" }))
  await user.click(await screen.findByRole("option", { name: /Pema Dorji/ }))
  await user.click(screen.getByRole("button", { name: "Apply filters" }))
  await waitFor(() => expect(actorId).toBe("person"))
  expect(purpose).toBe("audit-logs")
  // Reopening the filters still shows the name, never the ID.
  await user.click(screen.getByRole("button", { name: "Filters (1)" }))
  expect(
    await screen.findByRole("combobox", { name: "Person" })
  ).toHaveTextContent("Pema Dorji")
})
