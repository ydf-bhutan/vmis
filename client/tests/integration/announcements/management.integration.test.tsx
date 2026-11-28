import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { AnnouncementDetailPage } from "@/features/announcements/pages/announcement-detail-page"
import { AnnouncementsPage } from "@/features/announcements/pages/announcements-page"
import type { Announcement } from "@/features/announcements/types/announcement"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"

const navigation = vi.hoisted(() => ({ replace: vi.fn() }))
vi.mock("next/navigation", () => ({ useRouter: () => navigation }))
const origin = "https://api.vmis.test"
const base = `${origin}/api/v1/announcements`
const original: Announcement = {
  id: "announcement-1",
  title: "Community update",
  content: "Original description",
  status: "PUBLISHED",
  audience_label: "All Users",
  target_all: true,
  roles: [],
  locations: [],
  organizations: [],
  attachments: [],
  publish_at: "2026-11-01T08:00:00Z",
  published_at: "2026-11-01T08:00:00Z",
  publish_method: "NOW",
  scheduled_at: null,
  archived_at: null,
  created_at: "2026-11-01T08:00:00Z",
  updated_at: "2026-11-01T08:00:00Z",
  edited_at: null,
  excerpt: "Original description",
  attachment_count: 0,
}
let record: Announcement
let permissions: string[]
beforeEach(() => {
  record = { ...original }
  permissions = [
    "announcements.read",
    "announcements.update",
    "announcements.publish",
    "announcements.delete",
  ]
  navigation.replace.mockReset()
  setAccessToken("synthetic-access")
  server.use(
    http.get(`${origin}/api/v1/auth/me`, () =>
      HttpResponse.json({ data: { id: "admin-1", permissions } })
    ),
    http.get(`${base}/announcement-1`, () =>
      HttpResponse.json({ data: record })
    ),
    http.get(base, () =>
      HttpResponse.json({
        data: [record],
        meta: {
          page: 1,
          page_size: 10,
          total_items: 1,
          total_pages: 1,
          has_next: false,
          has_previous: false,
        },
      })
    )
  )
})

describe("announcement editing and deletion", () => {
  it("edits published content, sends the original version and displays Edited", async () => {
    record.content = "<p><strong>Formatted update</strong></p>"
    let body: Record<string, unknown> | undefined
    server.use(
      http.patch(`${base}/announcement-1`, async ({ request }) => {
        expect(request.headers.get("authorization")).toBe(
          "Bearer synthetic-access"
        )
        body = (await request.json()) as Record<string, unknown>
        record = {
          ...record,
          title: String(body.title),
          content: String(body.content),
          edited_at: "2026-11-03T08:00:00Z",
          updated_at: "2026-11-03T08:00:00Z",
        }
        return HttpResponse.json({ data: record })
      })
    )
    const user = userEvent.setup()
    const { unmount, queryClient } = renderWithProviders(
      <AnnouncementDetailPage announcementId="announcement-1" />
    )
    expect(
      await screen.findByRole("heading", { name: original.title })
    ).toBeInTheDocument()
    expect(
      screen.queryByText("Edited", { exact: true })
    ).not.toBeInTheDocument()
    await user.click(screen.getByRole("button", { name: "Edit" }))
    expect(
      screen.getByRole("textbox", { name: "Announcement Description" })
    ).toHaveTextContent("Formatted update")
    expect(
      screen.getByRole("textbox", { name: "Announcement Description" })
    ).not.toHaveTextContent("<p>")
    const title = screen.getByRole("textbox", { name: "Announcement Title" })
    await user.clear(title)
    await user.type(title, "Corrected community update")
    await user.click(screen.getByRole("button", { name: "Save changes" }))
    expect(
      await screen.findByText("Edited", { exact: true })
    ).toBeInTheDocument()
    expect(body).toMatchObject({
      title: "Corrected community update",
      expected_updated_at: original.updated_at,
      target_all: true,
    })
    unmount()
    queryClient.clear()
  })

  it("keeps unsaved changes and the opening version after a background refresh", async () => {
    let version: unknown
    server.use(
      http.patch(`${base}/announcement-1`, async ({ request }) => {
        version = ((await request.json()) as { expected_updated_at: string })
          .expected_updated_at
        return HttpResponse.json(
          {
            detail:
              "This announcement has changed. Reload it before editing again.",
          },
          { status: 409 }
        )
      })
    )
    const user = userEvent.setup()
    const { unmount, queryClient } = renderWithProviders(
      <AnnouncementDetailPage announcementId="announcement-1" />
    )
    await screen.findByRole("heading", { name: original.title })
    await user.click(screen.getByRole("button", { name: "Edit" }))
    await user.type(
      screen.getByRole("textbox", { name: "Announcement Title" }),
      " corrected"
    )
    record = { ...record, updated_at: "2026-11-03T09:00:00Z" }
    await queryClient.invalidateQueries({
      queryKey: ["announcements", "admin-1", "detail", "announcement-1"],
    })
    await user.click(screen.getByRole("button", { name: "Save changes" }))
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "This announcement has changed"
    )
    expect(version).toBe(original.updated_at)
    expect(
      screen.getByRole("textbox", { name: "Announcement Title" })
    ).toHaveValue(original.title + " corrected")
    unmount()
    queryClient.clear()
  })

  it("requires confirmation before deleting and navigates back on success", async () => {
    let deletes = 0
    server.use(
      http.delete(`${base}/announcement-1`, () => {
        deletes++
        return new HttpResponse(null, { status: 204 })
      })
    )
    const user = userEvent.setup()
    const { unmount, queryClient } = renderWithProviders(
      <AnnouncementDetailPage announcementId="announcement-1" />
    )
    await screen.findByRole("heading", { name: original.title })
    await user.click(screen.getByRole("button", { name: "Delete" }))
    await user.click(
      within(screen.getByRole("alertdialog")).getByRole("button", {
        name: "Cancel",
      })
    )
    expect(deletes).toBe(0)
    await user.click(screen.getByRole("button", { name: "Delete" }))
    await user.click(
      within(screen.getByRole("alertdialog")).getByRole("button", {
        name: "Delete announcement",
      })
    )
    await waitFor(() =>
      expect(navigation.replace).toHaveBeenCalledWith(
        "/dashboard/announcements"
      )
    )
    expect(deletes).toBe(1)
    unmount()
    queryClient.clear()
  })

  it("retains the confirmation and lets the administrator retry a failed delete", async () => {
    server.use(
      http.delete(`${base}/announcement-1`, () =>
        HttpResponse.json(
          { detail: "Delete failed. Please try again." },
          { status: 503 }
        )
      )
    )
    const user = userEvent.setup()
    const { unmount, queryClient } = renderWithProviders(
      <AnnouncementDetailPage announcementId="announcement-1" />
    )
    await screen.findByRole("heading", { name: original.title })
    await user.click(screen.getByRole("button", { name: "Delete" }))
    const dialog = within(screen.getByRole("alertdialog"))
    await user.click(
      dialog.getByRole("button", { name: "Delete announcement" })
    )
    expect(await dialog.findByRole("alert")).toHaveTextContent("Delete failed")
    expect(
      dialog.getByRole("button", { name: "Delete announcement" })
    ).toBeEnabled()
    expect(navigation.replace).not.toHaveBeenCalled()
    unmount()
    queryClient.clear()
  })

  it("shows the edited badge to readers without management actions", async () => {
    permissions = []
    record = { ...record, edited_at: "2026-11-03T08:00:00Z" }
    const { unmount, queryClient } = renderWithProviders(
      <AnnouncementDetailPage announcementId="announcement-1" />
    )
    expect(
      await screen.findByText("Edited", { exact: true })
    ).toBeInTheDocument()
    expect(
      screen.queryByRole("button", { name: "Edit" })
    ).not.toBeInTheDocument()
    expect(
      screen.queryByRole("button", { name: "Delete" })
    ).not.toBeInTheDocument()
    unmount()
    queryClient.clear()
  })

  it.each([true, false])(
    "shows edited metadata in the management table or reader feed (manager=%s)",
    async (manager) => {
      if (!manager) permissions = []
      record = { ...record, edited_at: "2026-11-03T08:00:00Z" }
      const { unmount, queryClient } = renderWithProviders(
        <AnnouncementsPage />
      )
      expect(
        await screen.findByText("Edited", { exact: true })
      ).toBeInTheDocument()
      unmount()
      queryClient.clear()
    }
  )
})
