import { screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"
import { ResourcesLibrary } from "@/features/resources/components/resources-library"
import { PublicResourcePage } from "@/features/resources/pages/public-resource-page"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"

const base = "https://api.vmis.test/api/v1/public/resources"
const row = {
  id: "resource-1",
  name: "Volunteer handbook",
  category: { id: "guides", name: "Guides" },
  resource_date: "2026-11-02",
  attachment_count: 1,
  youtube_video_id: null,
}
function page(data: unknown[] = [row], current = 1, hasNext = false) {
  return {
    data,
    meta: {
      page: current,
      page_size: 12,
      total_items: hasNext ? 13 : data.length,
      total_pages: hasNext ? 2 : current,
      has_next: hasNext,
      has_previous: current > 1,
    },
  }
}

beforeEach(() => {
  vi.stubGlobal(
    "IntersectionObserver",
    class {
      observe() {}
      disconnect() {}
    }
  )
})
afterEach(() => vi.unstubAllGlobals())

describe("public resource library", () => {
  it("filters learning platforms and opens their detail page", async () => {
    const requests: URL[] = []
    const platform = {
      ...row,
      name: "Online learning",
      attachment_count: 0,
      learning_platform_url: "https://example.com/course",
    }
    server.use(
      http.get(base, ({ request }) => {
        requests.push(new URL(request.url))
        return HttpResponse.json(page([platform]))
      }),
      http.get(`${base}/resource-1`, () =>
        HttpResponse.json({
          data: { ...platform, description: "", attachments: [] },
        })
      )
    )
    const user = userEvent.setup()
    const library = renderWithProviders(<ResourcesLibrary />)
    await screen.findByRole("heading", { name: "Online learning" })
    await user.click(screen.getByRole("tab", { name: "Learning platforms" }))
    await waitFor(() =>
      expect(requests.at(-1)?.searchParams.get("material_type")).toBe(
        "PLATFORMS"
      )
    )
    expect(screen.getByRole("link", { name: /View platform/ })).toHaveAttribute(
      "href",
      "/resources/resource-1"
    )
    library.unmount()
    library.queryClient.clear()
    const detail = renderWithProviders(
      <PublicResourcePage resourceId="resource-1" />
    )
    const link = await screen.findByRole("link", {
      name: /Visit learning platform/,
    })
    expect(link).toHaveAttribute("href", "https://example.com/course")
    expect(link).toHaveAttribute("rel", "noopener noreferrer")
    detail.unmount()
    detail.queryClient.clear()
  })
  it("browses anonymously, debounces search and loads the next page", async () => {
    const requests: URL[] = []
    server.use(
      http.get(base, ({ request }) => {
        expect(request.headers.get("authorization")).toBeNull()
        const url = new URL(request.url)
        requests.push(url)
        const next = url.searchParams.get("page") === "2"
        return HttpResponse.json(
          page(
            [
              {
                ...row,
                id: next ? "resource-2" : row.id,
                name: next ? "Second guide" : row.name,
              },
            ],
            next ? 2 : 1,
            !next
          )
        )
      })
    )
    const user = userEvent.setup()
    const { unmount, queryClient } = renderWithProviders(<ResourcesLibrary />)
    expect(
      await screen.findByRole("heading", { name: "Volunteer handbook" })
    ).toBeInTheDocument()
    await user.click(
      screen.getByRole("button", { name: "Load more resources" })
    )
    expect(
      await screen.findByRole("heading", { name: "Second guide" })
    ).toBeInTheDocument()
    expect(requests.map((url) => url.searchParams.get("page"))).toEqual([
      "1",
      "2",
    ])
    await user.type(
      screen.getByRole("textbox", { name: "Search resources" }),
      "safety"
    )
    await waitFor(() =>
      expect(requests.at(-1)?.searchParams.get("search")).toBe("safety")
    )
    expect(requests.at(-1)?.searchParams.get("page")).toBe("1")
    unmount()
    queryClient.clear()
  })

  it("loads public categories only when opened and filters videos on the server", async () => {
    let categoriesLoaded = 0
    const requests: URL[] = []
    server.use(
      http.get(base, ({ request }) => {
        requests.push(new URL(request.url))
        return HttpResponse.json(page())
      }),
      http.get(`${base}/categories`, () => {
        categoriesLoaded++
        return HttpResponse.json(page([row.category]))
      })
    )
    const user = userEvent.setup()
    const { unmount, queryClient } = renderWithProviders(<ResourcesLibrary />)
    await screen.findByRole("heading", { name: row.name })
    expect(categoriesLoaded).toBe(0)
    await user.click(
      screen.getByRole("combobox", { name: "Filter resources by category" })
    )
    await user.click(await screen.findByRole("option", { name: "Guides" }))
    await waitFor(() =>
      expect(requests.at(-1)?.searchParams.get("category_id")).toBe("guides")
    )
    await user.click(screen.getByRole("tab", { name: "Videos" }))
    await waitFor(() =>
      expect(requests.at(-1)?.searchParams.get("material_type")).toBe("VIDEOS")
    )
    const refresh = screen.getByRole("button", { name: "Refresh resources" })
    await waitFor(() => expect(refresh).toBeEnabled())
    const previousRequests = requests.length
    await user.click(refresh)
    await waitFor(() => expect(requests.length).toBe(previousRequests + 1))
    expect(requests.at(-1)?.searchParams.get("category_id")).toBe("guides")
    expect(requests.at(-1)?.searchParams.get("material_type")).toBe("VIDEOS")
    unmount()
    queryClient.clear()
  })

  it("distinguishes empty data from failed requests and offers retry", async () => {
    server.use(
      http.get(base, () =>
        HttpResponse.json({ detail: "Unavailable" }, { status: 422 })
      )
    )
    const user = userEvent.setup()
    const { unmount, queryClient } = renderWithProviders(<ResourcesLibrary />)
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Resources could not be loaded"
    )
    server.use(http.get(base, () => HttpResponse.json(page([]))))
    await user.click(screen.getByRole("button", { name: "Try again" }))
    expect(
      await screen.findByRole("heading", { name: "Resources are on their way" })
    ).toBeInTheDocument()
    expect(screen.queryByText("Volunteer handbook")).not.toBeInTheDocument()
    unmount()
    queryClient.clear()
  })

  it("shows a public video detail with the privacy-enhanced embed", async () => {
    server.use(
      http.get(`${base}/resource-1`, () =>
        HttpResponse.json({
          data: {
            ...row,
            youtube_video_id: "dQw4w9WgXcQ",
            description: "<p>How to volunteer</p>",
            attachments: [],
          },
        })
      )
    )
    const { unmount, queryClient } = renderWithProviders(
      <PublicResourcePage resourceId="resource-1" />
    )
    expect(
      await screen.findByRole("heading", { name: row.name })
    ).toBeInTheDocument()
    expect(screen.getByTitle(`${row.name} video`)).toHaveAttribute(
      "src",
      "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ"
    )
    unmount()
    queryClient.clear()
  })

  it("requests an anonymous inline PDF preview and keeps a separate download action", async () => {
    const previewUrl = "https://storage.example.test/handbook.pdf"
    server.use(
      http.get(`${base}/resource-1`, () =>
        HttpResponse.json({
          data: {
            ...row,
            description: "",
            attachments: [
              {
                id: "attachment-1",
                file_name: "handbook.pdf",
                mime_type: "application/pdf",
                file_size: 2048,
              },
            ],
          },
        })
      ),
      http.get(
        `${base}/resource-1/attachments/attachment-1/preview`,
        ({ request }) => {
          expect(request.headers.get("authorization")).toBeNull()
          return HttpResponse.json({
            data: {
              download_url: previewUrl,
              expires_at: "2099-01-01T00:00:00Z",
            },
          })
        }
      )
    )
    renderWithProviders(<PublicResourcePage resourceId="resource-1" />)
    expect(await screen.findByTitle("Read handbook.pdf")).toHaveAttribute(
      "src",
      previewUrl
    )
    expect(screen.getByRole("link", { name: "Open PDF" })).toHaveAttribute(
      "href",
      previewUrl
    )
    expect(screen.getByRole("button", { name: /Download/i })).toBeVisible()
  })

  it("hides unavailable details rather than exposing management actions", async () => {
    server.use(
      http.get(`${base}/resource-1`, () =>
        HttpResponse.json({ detail: "Resource not found" }, { status: 404 })
      )
    )
    const { unmount, queryClient } = renderWithProviders(
      <PublicResourcePage resourceId="resource-1" />
    )
    expect(
      await screen.findByRole("heading", { name: "Resource unavailable" })
    ).toBeInTheDocument()
    expect(
      screen.queryByRole("button", { name: "Edit" })
    ).not.toBeInTheDocument()
    unmount()
    queryClient.clear()
  })
})
