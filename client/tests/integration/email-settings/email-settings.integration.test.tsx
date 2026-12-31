import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { beforeEach, expect, it, vi } from "vitest"

import { setAccessToken } from "@/features/auth/lib/access-token"
import type { EmailSettings } from "@/features/email-settings/api/email-settings-api"
import { EmailSettingsPage } from "@/features/email-settings/pages/email-settings-page"
import { server } from "@/tests/mocks/server"
import { renderWithProviders } from "@/tests/render"

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}))

const origin = "https://api.vmis.test/api/v1"
const endpoint = `${origin}/admin/email-settings`
const admin = {
  id: "admin",
  username: "admin",
  email: "admin@example.com",
  status: "ACTIVE",
  permissions: ["email_delivery.manage", "emails.read", "emails.manage"],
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
  email_reply_to_address: "info@bhutanyouth.org",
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

const failed = {
  id: "0b8f7a52-0000-4000-8000-000000000001",
  recipient_name: "Karma Dorji",
  recipient_email: "karma@example.com",
  description: "Event reminder",
  problem:
    "The mail server did not accept this address. Check it for mistakes.",
  status: "FAILED",
  updated_at: "2026-12-30T04:00:00Z",
}

function failedPage(items: unknown[]) {
  return HttpResponse.json({
    data: items,
    meta: {
      page: 1,
      page_size: 10,
      total_items: items.length,
      total_pages: 1,
      has_next: false,
      has_previous: false,
    },
  })
}

function signInWith(permissions: string[]) {
  server.use(
    http.get(`${origin}/auth/me`, () =>
      HttpResponse.json({ data: { ...admin, permissions } })
    )
  )
}

beforeEach(() => {
  setAccessToken("synthetic-email-settings-token")
  server.use(
    http.get(`${origin}/auth/me`, () => HttpResponse.json({ data: admin })),
    http.get(endpoint, () => HttpResponse.json({ data: defaults })),
    http.get(`${origin}/admin/emails`, () => failedPage([])),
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

async function openTab(name: string) {
  await userEvent.click(await screen.findByRole("tab", { name }))
}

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
  await openTab("Limits")
  const limit = await screen.findByRole("spinbutton", {
    name: "Send attempts per 24 hours",
  })
  await userEvent.clear(limit)
  await userEvent.type(limit, "500")
  // The edit above must survive the change of tab.
  await openTab("Sender")
  const password = screen.getByLabelText("New SMTP password")
  expect(password).toHaveValue("")
  await userEvent.type(password, "synthetic-smtp-password")
  const replyTo = screen.getByRole("textbox", { name: "Reply-to address" })
  expect(replyTo).toHaveValue("info@bhutanyouth.org")
  await userEvent.clear(replyTo)
  await userEvent.click(
    screen.getByRole("button", { name: "Save email settings" })
  )
  await waitFor(() =>
    expect(payload).toMatchObject({
      version: 0,
      email_daily_limit: 500,
      email_reply_to_address: null,
      smtp_password: "synthetic-smtp-password",
    })
  )
  expect(
    await screen.findByRole("button", { name: "Restore default settings" })
  ).toBeVisible()
  expect(screen.getByLabelText("New SMTP password")).toHaveValue("")
})

it("opens the tab with the mistake when a field cannot be saved", async () => {
  renderWithProviders(<EmailSettingsPage />)
  await openTab("Limits")
  const limit = await screen.findByRole("spinbutton", {
    name: "Send attempts per 24 hours",
  })
  await userEvent.clear(limit)
  await openTab("Sender")
  expect(limit).not.toBeVisible()
  await userEvent.click(
    screen.getByRole("button", { name: "Save email settings" })
  )
  expect(screen.getByRole("tab", { name: "Limits" })).toHaveAttribute(
    "aria-selected",
    "true"
  )
  expect(limit).toBeVisible()
  expect(window.location.search).toBe("?tab=limits")
})

it("sends a test to the signed-in admin and announces the result", async () => {
  const test = {
    id: "0b8f7a52-0000-4000-8000-000000000002",
    recipient_email: admin.email,
    problem: null,
  }
  let body: string | undefined
  server.use(
    http.post(`${endpoint}/test`, async ({ request }) => {
      body = await request.text()
      return HttpResponse.json({ data: { ...test, status: "PENDING" } })
    }),
    http.get(`${endpoint}/test/${test.id}`, () =>
      HttpResponse.json({ data: { ...test, status: "SENT" } })
    )
  )
  renderWithProviders(<EmailSettingsPage />)
  await userEvent.click(
    await screen.findByRole("button", { name: "Send test email" })
  )
  expect(
    await screen.findByText(/^Sent to admin@example.com/, undefined, {
      timeout: 5_000,
    })
  ).toHaveAttribute("role", "status")
  // The browser never chooses who receives it.
  expect(body).toBe("")
}, 10_000)

it("explains why a test cannot be sent", async () => {
  server.use(
    http.post(`${endpoint}/test`, () =>
      HttpResponse.json(
        { detail: "Outbound email is turned off. Turn it on and save first." },
        { status: 409 }
      )
    )
  )
  renderWithProviders(<EmailSettingsPage />)
  await userEvent.click(
    await screen.findByRole("button", { name: "Send test email" })
  )
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "Outbound email is turned off. Turn it on and save first."
  )
})

it("lists failed emails in plain words and retries from the keyboard", async () => {
  let items = [failed]
  server.use(
    http.get(`${origin}/admin/emails`, ({ request }) => {
      expect(new URL(request.url).searchParams.get("status")).toBe("FAILED")
      return failedPage(items)
    }),
    http.post(`${origin}/admin/emails/${failed.id}/retry`, () => {
      items = []
      return HttpResponse.json({ data: { ...failed, status: "PENDING" } })
    })
  )
  renderWithProviders(<EmailSettingsPage />)
  const row = await screen.findByRole("row", { name: /Karma Dorji/ })
  expect(within(row).getByText("Event reminder")).toBeVisible()
  expect(within(row).getByText(failed.problem)).toBeVisible()
  expect(row).not.toHaveTextContent(failed.id)
  within(row)
    .getByRole("button", {
      name: "Retry event reminder for Karma Dorji",
    })
    .focus()
  await userEvent.keyboard("{Enter}")
  expect(
    await screen.findByRole("heading", { name: "No failed emails" })
  ).toBeVisible()
  // The button is gone, so focus stays with the list instead of the page top.
  expect(
    screen.getByRole("group", { name: "Failed emails list" })
  ).toHaveFocus()
})

it("shows only the failed emails to people who cannot change settings", async () => {
  signInWith(["emails.read"])
  server.use(http.get(`${origin}/admin/emails`, () => failedPage([failed])))
  renderWithProviders(<EmailSettingsPage />)
  expect(await screen.findByRole("row", { name: /Karma Dorji/ })).toBeVisible()
  expect(screen.queryByRole("button", { name: /Retry/ })).toBeNull()
  expect(screen.queryByRole("button", { name: "Send test email" })).toBeNull()
  expect(
    screen.queryByRole("button", { name: "Save email settings" })
  ).toBeNull()
})

it("hides the failed emails from people who cannot read them", async () => {
  signInWith(["email_delivery.manage"])
  renderWithProviders(<EmailSettingsPage />)
  expect(
    await screen.findByRole("button", { name: "Send test email" })
  ).toBeVisible()
  expect(screen.queryByRole("heading", { name: "Failed emails" })).toBeNull()
})
