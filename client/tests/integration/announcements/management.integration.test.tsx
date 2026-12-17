import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { AnnouncementDetailPage } from "@/features/announcements/pages/announcement-detail-page"
import { AnnouncementEditPage } from "@/features/announcements/pages/announcement-form-page"
import { AnnouncementsPage } from "@/features/announcements/pages/announcements-page"
import type { Announcement } from "@/features/announcements/types/announcement"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"

const navigation = vi.hoisted(() => ({ push: vi.fn(), replace: vi.fn() }))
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
  is_pinned: false,
  pinned_until: null,
  is_unread: false,
  read_at: null,
  read_count: 0,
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
  navigation.push.mockReset()
  navigation.replace.mockReset()
  setAccessToken("synthetic-access")
  server.use(
    http.get(`${origin}/api/v1/auth/me`, () =>
      HttpResponse.json({ data: { id: "admin-1", permissions } })
    ),
    http.get(`${base}/options`, () =>
      HttpResponse.json({
        data: {
          roles: [],
          locations: [],
          organizations: [],
          attachment: {
            purpose: "ANNOUNCEMENT_ATTACHMENT",
            max_size_bytes: 10485760,
            mime_types: ["application/pdf"],
          },
        },
      })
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
  it("edits published content on the edit page and sends the original version", async () => {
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
      <AnnouncementEditPage announcementId="announcement-1" />
    )
    const description = await screen.findByRole("textbox", {
      name: "Description",
    })
    expect(description).toHaveTextContent("Formatted update")
    expect(description).not.toHaveTextContent("<p>")
    const title = screen.getByRole("textbox", { name: /^Title/ })
    await user.clear(title)
    await user.type(title, "Corrected community update")
    await user.click(screen.getByRole("button", { name: "Save changes" }))
    await waitFor(() =>
      expect(navigation.push).toHaveBeenCalledWith(
        "/dashboard/announcements/announcement-1"
      )
    )
    expect(body).toMatchObject({
      title: "Corrected community update",
      expected_updated_at: original.updated_at,
      target_all: true,
      is_pinned: false,
      pinned_until: null,
      attachment_file_ids: [],
      remove_attachment_ids: [],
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
      <AnnouncementEditPage announcementId="announcement-1" />
    )
    await user.type(
      await screen.findByRole("textbox", { name: /^Title/ }),
      " corrected"
    )
    record = { ...record, updated_at: "2026-11-03T09:00:00Z" }
    await queryClient.invalidateQueries({
      queryKey: ["announcements", "admin-1", "detail", "announcement-1"],
    })
    await user.click(screen.getByRole("button", { name: "Save changes" }))
    await waitFor(() => expect(version).toBe(original.updated_at))
    expect(screen.getByRole("textbox", { name: /^Title/ })).toHaveValue(
      original.title + " corrected"
    )
    expect(navigation.push).not.toHaveBeenCalled()
    unmount()
    queryClient.clear()
  })

  it("removes an attachment and pins the announcement when editing", async () => {
    record = {
      ...record,
      attachments: [
        {
          id: "attachment-1",
          file_id: "file-1",
          file_name: "route-map.pdf",
          file_size: 204800,
          mime_type: "application/pdf",
          created_at: "2026-11-01T08:00:00Z",
        },
      ],
      attachment_count: 1,
    }
    let body: Record<string, unknown> | undefined
    server.use(
      http.patch(`${base}/announcement-1`, async ({ request }) => {
        body = (await request.json()) as Record<string, unknown>
        return HttpResponse.json({ data: record })
      })
    )
    const user = userEvent.setup()
    const { unmount, queryClient } = renderWithProviders(
      <AnnouncementEditPage announcementId="announcement-1" />
    )
    await user.click(
      await screen.findByRole("button", { name: "Remove route-map.pdf" })
    )
    expect(
      screen.getByText("1 attachment will be removed when you save.")
    ).toBeInTheDocument()
    expect(
      screen.queryByRole("button", { name: "View route-map.pdf" })
    ).not.toBeInTheDocument()
    await user.click(screen.getByRole("switch", { name: "Pin to the top" }))
    await user.click(screen.getByRole("button", { name: "Save changes" }))
    await waitFor(() => expect(body).toBeDefined())
    expect(body).toMatchObject({
      remove_attachment_ids: ["attachment-1"],
      attachment_file_ids: [],
      is_pinned: true,
      pinned_until: null,
    })
    unmount()
    queryClient.clear()
  })

  it("links managers to the edit page from the details", async () => {
    const { unmount, queryClient } = renderWithProviders(
      <AnnouncementDetailPage announcementId="announcement-1" />
    )
    expect(await screen.findByRole("button", { name: "Edit" })).toHaveAttribute(
      "href",
      "/dashboard/announcements/announcement-1/edit"
    )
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
