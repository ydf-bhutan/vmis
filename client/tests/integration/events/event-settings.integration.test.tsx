import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { beforeEach, describe, expect, it, vi } from "vitest"

import { setAccessToken } from "@/features/auth/lib/access-token"
import { EventSettingsPage } from "@/features/events/pages/event-settings-page"
import { server } from "@/tests/mocks/server"
import { renderWithProviders } from "@/tests/render"

const navigation = vi.hoisted(() => ({ push: vi.fn() }))
vi.mock("next/navigation", () => ({ useRouter: () => navigation }))

const origin = "https://api.vmis.test/api/v1"
const endpoint = `${origin}/events/settings`
const admin = {
  id: "admin",
  username: "admin",
  email: "admin@example.com",
  status: "ACTIVE",
  permissions: ["events.settings.read", "events.settings.update"],
}
const defaults = {
  auto_finalize_enabled: true,
  auto_finalize_after_days: 14,
  minimum_gap_minutes: 60,
  admins_earn_service_hours: false,
  version: 0,
  updated_at: null,
}

beforeEach(() => {
  vi.clearAllMocks()
  setAccessToken("synthetic-event-settings-token")
  server.use(
    http.get(`${origin}/auth/me`, () => HttpResponse.json({ data: admin })),
    http.get(endpoint, () => HttpResponse.json({ data: defaults }))
  )
})

describe("event settings", () => {
  it("saves a new waiting period with the version it was read at", async () => {
    let payload: unknown
    server.use(
      http.put(endpoint, async ({ request }) => {
        payload = await request.json()
        return HttpResponse.json({
          data: {
            ...(payload as object),
            version: 1,
            updated_at: "2026-12-17T08:00:00Z",
          },
        })
      })
    )
    renderWithProviders(<EventSettingsPage />)
    const days = await screen.findByRole("spinbutton", {
      name: "Days after the event ends",
    })
    const save = screen.getByRole("button", { name: "Save settings" })
    expect(days).toHaveValue(14)
    expect(save).toBeDisabled()

    await userEvent.clear(days)
    await userEvent.type(days, "30")
    await userEvent.click(save)

    await waitFor(() =>
      expect(payload).toEqual({
        auto_finalize_enabled: true,
        auto_finalize_after_days: 30,
        minimum_gap_minutes: 60,
        admins_earn_service_hours: false,
        version: 0,
      })
    )
    await waitFor(() => expect(save).toBeDisabled())
  })

  it("keeps administrators from earning hours until it is turned on", async () => {
    let payload: unknown
    server.use(
      http.put(endpoint, async ({ request }) => {
        payload = await request.json()
        return HttpResponse.json({
          data: { ...(payload as object), version: 1 },
        })
      })
    )
    renderWithProviders(<EventSettingsPage />)
    const toggle = await screen.findByRole("switch", {
      name: "Administrators earn service hours and badges",
    })
    expect(toggle).not.toBeChecked()
    await userEvent.click(toggle)
    await userEvent.click(screen.getByRole("button", { name: "Save settings" }))
    await waitFor(() =>
      expect(payload).toMatchObject({ admins_earn_service_hours: true })
    )
    expect(toggle).toBeChecked()
  })

  it("rejects a waiting period outside 1 to 90 days without saving", async () => {
    const save = vi.fn()
    server.use(
      http.put(endpoint, () => {
        save()
        return HttpResponse.json({ data: defaults })
      })
    )
    renderWithProviders(<EventSettingsPage />)
    const days = await screen.findByRole("spinbutton", {
      name: "Days after the event ends",
    })
    await userEvent.clear(days)
    await userEvent.type(days, "91")
    await userEvent.click(screen.getByRole("button", { name: "Save settings" }))
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Enter a whole number of days from 1 to 90."
    )
    expect(save).not.toHaveBeenCalled()
  })

  it("hides the waiting period when automatic finalizing is turned off", async () => {
    renderWithProviders(<EventSettingsPage />)
    const toggle = await screen.findByRole("switch", {
      name: "Finalize automatically",
    })
    await userEvent.click(toggle)
    expect(
      screen.queryByRole("spinbutton", { name: "Days after the event ends" })
    ).not.toBeInTheDocument()
    expect(
      screen.getByText("Records stay open until an organiser finalizes them.")
    ).toBeVisible()
  })

  it("keeps unsaved changes after a conflict and reloads on request", async () => {
    let reads = 0
    server.use(
      http.get(endpoint, () => {
        reads++
        return HttpResponse.json({
          data: reads > 1 ? { ...defaults, version: 2 } : defaults,
        })
      }),
      http.put(endpoint, () =>
        HttpResponse.json(
          { detail: "Settings changed. Reload before saving." },
          { status: 409 }
        )
      )
    )
    renderWithProviders(<EventSettingsPage />)
    const toggle = await screen.findByRole("switch", {
      name: "Finalize automatically",
    })
    await userEvent.click(toggle)
    await userEvent.click(screen.getByRole("button", { name: "Save settings" }))
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Settings changed"
    )
    expect(toggle).not.toBeChecked()
    await userEvent.click(
      screen.getByRole("button", { name: "Reload latest settings" })
    )
    const dialog = await screen.findByRole("alertdialog")
    await userEvent.click(
      within(dialog).getByRole("button", { name: "Reload settings" })
    )
    await waitFor(() =>
      expect(
        screen.getByRole("switch", { name: "Finalize automatically" })
      ).toBeChecked()
    )
  })

  it("is view-only without the update permission", async () => {
    server.use(
      http.get(`${origin}/auth/me`, () =>
        HttpResponse.json({
          data: { ...admin, permissions: ["events.settings.read"] },
        })
      )
    )
    renderWithProviders(<EventSettingsPage />)
    expect(await screen.findByText(/view-only access/)).toBeVisible()
    expect(
      screen.getByRole("switch", { name: "Finalize automatically" })
    ).toHaveAttribute("aria-disabled", "true")
    expect(
      screen.queryByRole("button", { name: "Save settings" })
    ).not.toBeInTheDocument()
  })
})
