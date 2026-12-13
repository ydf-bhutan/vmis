import { screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { ResourceFormPage } from "@/features/resources/pages/resource-form-page"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"

const navigation = vi.hoisted(() => ({ push: vi.fn() }))
vi.mock("next/navigation", () => ({ useRouter: () => navigation }))

const origin = "https://api.vmis.test"
const categoryId = "130d6651-d82b-49ab-a7d6-ebfd549fb6e7"
const record = {
  id: "resource-1",
  name: "Training guide",
  category: { id: categoryId, name: "Guides" },
  resource_date: "2026-11-02",
  description: "",
  youtube_video_id: null,
  access_all: true,
  is_public: false,
  access_label: "Everyone",
  roles: [],
  status: "ACTIVE",
  attachments: [],
}

beforeEach(() => {
  setAccessToken("synthetic-access")
  navigation.push.mockReset()
  server.use(
    http.get(`${origin}/api/v1/auth/me`, () =>
      HttpResponse.json({
        data: {
          id: "manager-1",
          permissions: [
            "resources.create",
            "resources.read",
            "resources.update",
            "files.upload",
          ],
        },
      })
    ),
    http.get(`${origin}/api/v1/resources/options`, () =>
      HttpResponse.json({
        data: {
          categories: [record.category],
          roles: [],
          attachment: {
            max_size_bytes: 10485760,
            mime_types: ["application/pdf"],
          },
        },
      })
    )
  )
})

describe("resource material selection", () => {
  it("saves a learning platform link without documents or a video", async () => {
    let body: Record<string, unknown> | undefined
    server.use(
      http.patch(
        `${origin}/api/v1/resources/resource-1`,
        async ({ request }) => {
          body = (await request.json()) as Record<string, unknown>
          return HttpResponse.json({ data: { ...record, ...body } })
        }
      ),
      http.get(`${origin}/api/v1/resources/resource-1`, () =>
        HttpResponse.json({ data: record })
      )
    )
    const user = userEvent.setup()
    const view = renderWithProviders(
      <ResourceFormPage resourceId="resource-1" />
    )
    await screen.findByRole("radio", { name: "Learning platform" })
    await user.click(screen.getByRole("radio", { name: "Learning platform" }))
    await user.type(
      screen.getByRole("textbox", { name: "Learning platform link *" }),
      "https://example.com/course"
    )
    await user.click(screen.getByRole("button", { name: "Save changes" }))
    await waitFor(() =>
      expect(body).toMatchObject({
        learning_platform_url: "https://example.com/course",
        youtube_url: null,
        attachment_file_ids: [],
      })
    )
    view.unmount()
    view.queryClient.clear()
  })
  it("makes website visibility an explicit audience choice", async () => {
    let body: Record<string, unknown> | undefined
    server.use(
      http.get(`${origin}/api/v1/resources/resource-1`, () =>
        HttpResponse.json({ data: record })
      ),
      http.patch(
        `${origin}/api/v1/resources/resource-1`,
        async ({ request }) => {
          body = (await request.json()) as Record<string, unknown>
          return HttpResponse.json({ data: { ...record, ...body } })
        }
      )
    )
    const user = userEvent.setup()
    const { unmount, queryClient } = renderWithProviders(
      <ResourceFormPage resourceId="resource-1" />
    )
    expect(
      await screen.findByRole("radio", { name: "Everyone in VMIS" })
    ).toBeChecked()
    expect(screen.getByRole("radio", { name: "Public" })).not.toBeChecked()
    await user.click(screen.getByRole("radio", { name: "Public" }))
    await user.click(screen.getByRole("button", { name: "Save changes" }))
    await waitFor(() =>
      expect(body).toMatchObject({
        is_public: true,
        access_all: true,
        role_ids: [],
      })
    )
    unmount()
    queryClient.clear()
  })
  it("switches from PDFs to video and never uploads hidden PDF selections", async () => {
    let body: Record<string, unknown> | undefined
    server.use(
      http.post(`${origin}/api/v1/resources`, async ({ request }) => {
        body = (await request.json()) as Record<string, unknown>
        return HttpResponse.json({
          data: { ...record, youtube_video_id: "dQw4w9WgXcQ" },
        })
      })
    )
    const user = userEvent.setup()
    const { container, unmount, queryClient } = renderWithProviders(
      <ResourceFormPage />
    )
    await screen.findByRole("textbox", { name: "Resource name *" })
    await user.type(
      screen.getByRole("textbox", { name: "Resource name *" }),
      "Video training"
    )
    await user.click(screen.getByRole("combobox", { name: "Category" }))
    await user.click(await screen.findByRole("option", { name: "Guides" }))
    const picker =
      container.querySelector<HTMLInputElement>('input[type="file"]')!
    await user.upload(
      picker,
      new File(["synthetic PDF"], "guide.pdf", { type: "application/pdf" })
    )
    expect(screen.getByText("guide.pdf")).toBeInTheDocument()
    await user.click(screen.getByRole("radio", { name: "YouTube video" }))
    expect(
      screen.queryByRole("button", { name: "Upload Files" })
    ).not.toBeInTheDocument()
    await user.type(
      screen.getByRole("textbox", { name: "YouTube video link *" }),
      "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    )
    await user.click(screen.getByRole("button", { name: "Publish resource" }))
    await waitFor(() =>
      expect(navigation.push).toHaveBeenCalledWith("/dashboard/resources")
    )
    expect(body).toMatchObject({
      name: "Video training",
      youtube_url: "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
      attachment_file_ids: [],
      access_all: true,
    })
    unmount()
    queryClient.clear()
  })

  it("preserves saved documents and prevents switching that resource to video", async () => {
    const user = userEvent.setup()
    server.use(
      http.get(`${origin}/api/v1/resources/resource-1`, () =>
        HttpResponse.json({
          data: {
            ...record,
            attachments: [
              {
                id: "attachment-1",
                file_name: "handbook.pdf",
                file_size: 1024,
                mime_type: "application/pdf",
              },
            ],
          },
        })
      )
    )
    const { unmount, queryClient } = renderWithProviders(
      <ResourceFormPage resourceId="resource-1" />
    )
    await screen.findByText("handbook.pdf")
    const videoOption = screen.getByRole("radio", { name: "YouTube video" })
    expect(videoOption).toHaveAttribute("aria-disabled", "true")
    await user.click(videoOption)
    expect(
      screen.queryByRole("textbox", { name: "YouTube video link *" })
    ).not.toBeInTheDocument()
    unmount()
    queryClient.clear()
  })
})
