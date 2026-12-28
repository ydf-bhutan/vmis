import { screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { beforeEach, expect, it, vi } from "vitest"

import { setAccessToken } from "@/features/auth/lib/access-token"
import type { EmailSettings } from "@/features/email-settings/api/email-settings-api"
import { EmailSettingsPage } from "@/features/email-settings/pages/email-settings-page"
import { server } from "@/tests/mocks/server"
import { renderWithProviders } from "@/tests/render"

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }))

const origin = "https://api.vmis.test/api/v1"
const endpoint = `${origin}/admin/email-settings`
const admin = {
  id: "admin",
  username: "admin",
  email: "admin@example.com",
  status: "ACTIVE",
  permissions: ["email_delivery.manage"],
}
const defaults: EmailSettings = {
  email_enabled: true,
  email_smtp_host: "smtp.gmail.com",
  email_smtp_port: 587,
  email_smtp_security: "STARTTLS",
  email_smtp_auth: "PASSWORD",
  email_smtp_username: "sender@example.com",
  email_from_address: "sender@example.com",
  email_from_name: "VMIS",
  email_rate_per_minute: 20,
  email_daily_limit: 400,
  email_critical_rate_reserve: 5,
  email_critical_daily_reserve: 80,
  notification_max_inflight: 32,
  email_critical_inflight_reserve: 4,
  email_smtp_timeout_seconds: 30,
  email_job_lease_seconds: 120,
  email_max_attempts: 5,
  email_retry_base_seconds: 30,
  email_retry_max_seconds: 3600,
  email_verification_ttl_seconds: 600,
  version: 0,
  source: "environment",
  updated_at: null,
  password_source: "environment",
  can_store_password: true,
  allowed_smtp_hosts: ["smtp.gmail.com", "smtp-relay.gmail.com"],
}

beforeEach(() => {
  setAccessToken("synthetic-email-settings-token")
  server.use(
    http.get(`${origin}/auth/me`, () => HttpResponse.json({ data: admin })),
    http.get(endpoint, () => HttpResponse.json({ data: defaults })),
    http.get(`${endpoint}/quota`, () =>
      HttpResponse.json({
        data: {
          enabled: true,
          windows: [
            {
              window: "day",
              used: 27,
              limit: 400,
              reserved: 80,
              critical_used: 4,
            },
          ],
          counts: { PENDING: 5 },
          oldest_ready_critical_at: null,
          last_accepted_at: null,
          pause: null,
        },
      })
    )
  )
})

it("shows quota usage and saves sender changes with the reviewed version", async () => {
  let payload: unknown
  server.use(
    http.put(endpoint, async ({ request }) => {
      payload = await request.json()
      return HttpResponse.json({
        data: {
          ...defaults,
          email_daily_limit: 500,
          source: "saved",
          version: 1,
        },
      })
    })
  )
  renderWithProviders(<EmailSettingsPage />)
  expect(await screen.findByText("27 of 400 attempts used")).toBeVisible()
  const limit = await screen.findByRole("spinbutton", {
    name: "Send attempts per 24 hours",
  })
  const password = screen.getByLabelText("New SMTP password")
  expect(password).toHaveValue("")
  await userEvent.clear(limit)
  await userEvent.type(limit, "500")
  await userEvent.type(password, "synthetic-smtp-password")
  await userEvent.click(
    screen.getByRole("button", { name: "Save email settings" })
  )
  await waitFor(() =>
    expect(payload).toMatchObject({
      version: 0,
      email_daily_limit: 500,
      smtp_password: "synthetic-smtp-password",
    })
  )
  expect(
    await screen.findByRole("button", { name: "Restore environment defaults" })
  ).toBeVisible()
  expect(screen.getByLabelText("New SMTP password")).toHaveValue("")
})
