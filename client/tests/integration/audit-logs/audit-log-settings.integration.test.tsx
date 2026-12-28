import { screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw"
import { beforeEach, expect, it, vi } from "vitest"

import { AuditLogSettingsPage } from "@/features/audit-logs/pages/audit-log-settings-page"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { server } from "@/tests/mocks/server"
import { renderWithProviders } from "@/tests/render"

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }))

const origin = "https://api.vmis.test/api/v1"
const endpoint = `${origin}/admin/audit-log-settings`
const admin = {
  id: "audit-manager",
  username: "audit-manager",
  status: "ACTIVE",
  permissions: ["audit_logs.retention.manage"],
}

const defaults = {
  version: 0,
  retention_days: 365,
  enabled: false,
  schedule: "daily",
  timezone: "UTC",
  updated_at: null,
  next_run_at: null,
  last_run: null,
  last_successful_run: null,
}

beforeEach(() => {
  setAccessToken("synthetic-audit-settings-token")
  server.use(
    http.get(`${origin}/auth/me`, () => HttpResponse.json({ data: admin })),
    http.get(endpoint, () => HttpResponse.json({ data: defaults }))
  )
})

it("requires a preview before submission and keeps a conflicting draft", async () => {
  let savedBody: unknown
  server.use(
    http.post(`${endpoint}/preview`, () =>
      HttpResponse.json({
        data: { cutoff: "2026-01-01T00:00:00Z", eligible_count: 19 },
      })
    ),
    http.put(endpoint, async ({ request }) => {
      savedBody = await request.json()
      return HttpResponse.json(
        { detail: "Retention settings changed. Reload before saving." },
        { status: 409 }
      )
    })
  )
  renderWithProviders(<AuditLogSettingsPage />)
  const days = await screen.findByRole("spinbutton", {
    name: /Retention period/,
  })
  await userEvent.clear(days)
  await userEvent.type(days, "30")
  await userEvent.click(screen.getByRole("button", { name: "Preview cleanup" }))
  expect(await screen.findByText(/19 audit records/)).toBeVisible()
  expect(savedBody).toBeUndefined()
  await userEvent.click(
    screen.getByRole("button", { name: "Confirm and save" })
  )
  await waitFor(() =>
    expect(savedBody).toMatchObject({
      confirm_expiration: true,
      version: 0,
      retention_days: 30,
    })
  )
  expect(
    await screen.findByRole("button", { name: "Reload saved settings" })
  ).toBeVisible()
  expect(days).toHaveValue(30)
})

it("shows last-run progress, prior success, and retry guidance", async () => {
  const run = {
    id: "068c5bf2-cfc5-4afd-945b-93ebce1c2286",
    started_at: "2026-12-20T00:00:00Z",
    cutoff: "2026-01-01T00:00:00Z",
    deleted_count: 500,
  }
  server.use(
    http.get(endpoint, () =>
      HttpResponse.json({
        data: {
          ...defaults,
          version: 3,
          enabled: true,
          next_run_at: "2026-12-21T00:00:00Z",
          last_run: {
            ...run,
            status: "running",
            finished_at: null,
            failure_code: "BATCH_FAILED_WILL_RETRY",
          },
          last_successful_run: {
            ...run,
            status: "succeeded",
            finished_at: "2026-12-19T00:00:00Z",
            failure_code: null,
          },
        },
      })
    )
  )
  renderWithProviders(<AuditLogSettingsPage />)
  expect(await screen.findByText("500", { exact: true })).toBeVisible()
  expect(screen.getByText("Last successful run")).toBeVisible()
  expect(screen.getByRole("alert")).toHaveTextContent(run.id)
})
