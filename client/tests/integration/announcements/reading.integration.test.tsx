import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { AnnouncementBanner } from "@/features/announcements/components/announcement-banner"
import { AnnouncementDetailPage } from "@/features/announcements/pages/announcement-detail-page"
import { AnnouncementFormPage } from "@/features/announcements/pages/announcement-form-page"
import type {
  Announcement,
  AnnouncementSummary,
} from "@/features/announcements/types/announcement"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"

const navigation = vi.hoisted(() => ({
  pathname: "/dashboard",
  push: vi.fn(),
  replace: vi.fn(),
}))
vi.mock("next/navigation", () => ({
  usePathname: () => navigation.pathname,
  useRouter: () => navigation,
}))

const origin = "https://api.vmis.test"
const base = `${origin}/api/v1/announcements`
const summary: AnnouncementSummary = {
  id: "announcement-1",
  title: "Monthly cleanup",
  status: "PUBLISHED",
  audience_label: null,
  publish_at: "2026-12-10T08:00:00Z",
  created_at: "2026-12-10T08:00:00Z",
  updated_at: "2026-12-10T08:00:00Z",
  edited_at: null,
  excerpt: "Meet at the clock tower.",
  attachment_count: 1,
  is_pinned: false,
  is_unread: true,
}
const detail: Announcement = {
  ...summary,
  content: "<p>Meet at the clock tower.</p>",
  publish_method: "NOW",
  target_all: null,
  roles: [],
  locations: [],
  organizations: [],
  attachments: [
    {
      id: "attachment-1",
      file_id: "file-1",
      file_name: "route-map.pdf",
      file_size: 204800,
      mime_type: "application/pdf",
      created_at: "2026-12-10T08:00:00Z",
    },
  ],
  scheduled_at: null,
  published_at: "2026-12-10T08:00:00Z",
  archived_at: null,
  pinned_until: null,
  read_at: null,
  read_count: null,
}
let permissions: string[]
let reads: string[]

beforeEach(() => {
  permissions = []
  reads = []
  navigation.pathname = "/dashboard"
  setAccessToken("synthetic-access")
  server.use(
    http.get(`${origin}/api/v1/auth/me`, () =>
      HttpResponse.json({ data: { id: "reader-1", permissions } })
    ),
    http.post(`${base}/:id/read`, ({ params }) => {
      reads.push(String(params.id))
      return new HttpResponse(null, { status: 204 })
    })
  )
})

describe("announcement banner", () => {
  it("shows the newest unread announcement and marks it read on dismiss", async () => {
    server.use(
      http.get(`${base}/feed`, () =>
        HttpResponse.json({
          data: {
            unread_count: 3,
            latest_unread: summary,
            pinned: [],
            recent: [summary],
          },
        })
      )
    )
    const user = userEvent.setup()
    const { queryClient } = renderWithProviders(<AnnouncementBanner />)
    const banner = await screen.findByRole("region", {
      name: "New announcement",
    })
    expect(
      within(banner).getByRole("link", { name: "Monthly cleanup" })
    ).toHaveAttribute("href", "/dashboard/announcements/announcement-1")
    expect(within(banner).getByText("2 more unread")).toBeInTheDocument()
    await user.click(
      within(banner).getByRole("button", { name: "Dismiss “Monthly cleanup”" })
    )
    expect(
      screen.queryByRole("region", { name: "New announcement" })
    ).not.toBeInTheDocument()
    await waitFor(() => expect(reads).toEqual(["announcement-1"]))
    queryClient.clear()
  })

  it("stays out of the way on the announcement pages", async () => {
    navigation.pathname = "/dashboard/announcements"
    const feed = vi.fn()
    server.use(
      http.get(`${base}/feed`, () => {
        feed()
        return HttpResponse.json({ data: null })
      })
    )
    const { container, queryClient } = renderWithProviders(
      <AnnouncementBanner />
    )
    await new Promise((resolve) => setTimeout(resolve, 20))
    expect(container).toBeEmptyDOMElement()
    expect(feed).not.toHaveBeenCalled()
    queryClient.clear()
  })
})

describe("reading an announcement", () => {
  it("records the read once and opens attachments in the app", async () => {
    const previews: string[] = []
    server.use(
      http.get(`${base}/announcement-1`, () =>
        HttpResponse.json({ data: detail })
      ),
      http.get(
        `${base}/announcement-1/attachments/attachment-1`,
        ({ request }) => {
          previews.push(new URL(request.url).search)
          return HttpResponse.json({
            data: {
              file_id: "file-1",
              download_url: "https://files.vmis.test/route-map.pdf",
              expires_at: "2026-12-10T09:00:00Z",
            },
          })
        }
      )
    )
    const user = userEvent.setup()
    const { queryClient } = renderWithProviders(
      <AnnouncementDetailPage announcementId="announcement-1" />
    )
    await screen.findByText("Meet at the clock tower.")
    await waitFor(() => expect(reads).toEqual(["announcement-1"]))

    await user.click(screen.getByRole("button", { name: "View route-map.pdf" }))
    const dialog = await screen.findByRole("dialog")
    expect(
      await within(dialog).findByTitle("Attachment preview")
    ).toHaveAttribute(
      "src",
      "https://files.vmis.test/route-map.pdf#view=FitH&navpanes=0"
    )
    expect(previews).toEqual(["?preview=true"])
    expect(
      within(dialog).getByRole("button", { name: "Download" })
    ).toBeEnabled()
    expect(reads).toEqual(["announcement-1"])
    queryClient.clear()
  })

  it("shows managers how many readers opened it", async () => {
    permissions = ["announcements.read"]
    server.use(
      http.get(`${base}/announcement-1`, () =>
        HttpResponse.json({
          data: {
            ...detail,
            is_unread: false,
            target_all: true,
            audience_label: "All Users",
            read_count: 2,
          },
        })
      ),
      http.get(`${base}/announcement-1/readers`, () =>
        HttpResponse.json({
          data: [
            {
              user_id: "user-1",
              name: "Karma Wangmo",
              read_at: "2026-12-11T08:00:00Z",
            },
            {
              user_id: "user-2",
              name: "Sonam Dorji",
              read_at: "2026-12-10T09:00:00Z",
            },
          ],
          meta: {
            page: 1,
            page_size: 10,
            total_items: 2,
            total_pages: 1,
            has_next: false,
            has_previous: false,
          },
        })
      )
    )
    const user = userEvent.setup()
    const { queryClient } = renderWithProviders(
      <AnnouncementDetailPage announcementId="announcement-1" />
    )
    expect(await screen.findByText("2 people")).toBeInTheDocument()
    await user.click(screen.getByRole("button", { name: "View readers" }))
    const readers = await screen.findByRole("list", { name: "Readers" })
    expect(within(readers).getByText("Karma Wangmo")).toBeInTheDocument()
    expect(within(readers).getByText("Sonam Dorji")).toBeInTheDocument()
    expect(reads).toEqual([])
    queryClient.clear()
  })
})

describe("creating an announcement", () => {
  it("requires a description before publishing", async () => {
    permissions = [
      "announcements.read",
      "announcements.create",
      "announcements.publish",
    ]
    const created = vi.fn()
    server.use(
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
      http.post(base, () => {
        created()
        return HttpResponse.json({ data: detail }, { status: 201 })
      })
    )
    const user = userEvent.setup()
    const { queryClient } = renderWithProviders(<AnnouncementFormPage />)
    await user.type(await screen.findByLabelText(/^Title/), "Monthly cleanup")
    await user.click(
      screen.getByRole("button", { name: "Publish announcement" })
    )
    expect(
      await screen.findByText("Add a description before publishing.")
    ).toBeInTheDocument()
    expect(created).not.toHaveBeenCalled()
    queryClient.clear()
  })
})
