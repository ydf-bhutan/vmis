import { act, renderHook, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { QueryClientProvider } from "@tanstack/react-query"
import { http, HttpResponse } from "msw/http"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { setResourceActive } from "@/features/resources/api/resources-api"
import { ResourceCategoryFilter } from "@/features/resources/components/resource-category-filter"
import {
  useManagedResources,
  useResourceFilterCategories,
} from "@/features/resources/hooks/use-resources"
import { ResourcesManagementPage } from "@/features/resources/pages/resources-management-page"
import type {
  ManagedResource,
  ResourceFilters,
} from "@/features/resources/types/resource"
import { createTestQueryClient, renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"

const origin = "https://api.vmis.test"
const filters: ResourceFilters = {
  page: 2,
  search: "safety",
  status: "ACTIVE",
  category_id: "category-1",
  material_type: "ANY",
  sort_by: "resource_date",
  sort_order: "desc",
}
const resource: ManagedResource = {
  id: "resource-1",
  name: "Safety Guide",
  category: { id: "category-1", name: "Guides" },
  resource_date: "2026-10-01",
  status: "DRAFT",
  is_public: false,
  access_label: "Assigned roles",
  attachment_count: 0,
  youtube_video_id: null,
  created_at: "2026-10-01T00:00:00Z",
  updated_at: "2026-10-01T00:00:00Z",
  description: "A synthetic guide",
  access_all: false,
  roles: [{ id: "role-1", name: "Coordinator" }],
  attachments: [],
  archived_at: null,
}

beforeEach(() => {
  setAccessToken("synthetic-access")
  server.use(
    http.get(`${origin}/api/v1/auth/me`, () =>
      HttpResponse.json({ data: { id: "manager-1", permissions: [] } })
    )
  )
})

describe("resource library query and lifecycle API", () => {
  it("refreshes the sorted resource table and keeps the sort in card view", async () => {
    const requests: URLSearchParams[] = []
    server.use(
      http.get(`${origin}/api/v1/auth/me`, () =>
        HttpResponse.json({
          data: { id: "manager-1", permissions: ["resources.read"] },
        })
      ),
      http.get(`${origin}/api/v1/resources`, ({ request }) => {
        requests.push(new URL(request.url).searchParams)
        return HttpResponse.json({
          data: [resource],
          meta: {
            page: 1,
            page_size: 12,
            total_items: 1,
            total_pages: 1,
            has_next: false,
            has_previous: false,
          },
        })
      })
    )
    const user = userEvent.setup()
    renderWithProviders(<ResourcesManagementPage />)
    await user.click(await screen.findByRole("tab", { name: "Table view" }))
    expect(
      screen.queryByRole("combobox", { name: "Sort resources" })
    ).not.toBeInTheDocument()
    await user.click(
      await screen.findByRole("button", { name: "Sort by Resource ascending" })
    )
    expect(
      (
        await screen.findByRole("button", {
          name: "Sort by Resource descending",
        })
      ).closest("th")
    ).toHaveAttribute("aria-sort", "ascending")
    expect(Object.fromEntries(requests.at(-1)!)).toMatchObject({
      sort_by: "name",
      sort_order: "asc",
    })
    await user.click(
      screen.getByRole("button", { name: "Sort by Resource date descending" })
    )
    expect(
      (
        await screen.findByRole("button", {
          name: "Sort by Resource date ascending",
        })
      ).closest("th")
    ).toHaveAttribute("aria-sort", "descending")
    expect(Object.fromEntries(requests.at(-1)!)).toMatchObject({
      sort_by: "resource_date",
      sort_order: "desc",
    })
    const requestCount = requests.length
    const sortedParams = requests.at(-1)?.toString()
    await user.click(screen.getByRole("button", { name: "Refresh records" }))
    await waitFor(() => expect(requests).toHaveLength(requestCount + 1))
    expect(requests.at(-1)?.toString()).toBe(sortedParams)
    await user.click(screen.getByRole("tab", { name: "Card view" }))
    expect(
      screen.getByRole("combobox", { name: "Sort resources" })
    ).toHaveTextContent("Resource date newest")
  })

  it("loads another category page inside the dropdown without a search field", async () => {
    const pages: number[] = []
    server.use(
      http.get(`${origin}/api/v1/resources/categories`, ({ request }) => {
        const page = Number(new URL(request.url).searchParams.get("page"))
        pages.push(page)
        return HttpResponse.json({
          data: [{ id: `category-${page}`, name: `Category ${page}` }],
          meta: {
            page,
            page_size: 20,
            total_items: 21,
            total_pages: 2,
            has_next: page === 1,
            has_previous: page > 1,
          },
        })
      })
    )
    const onChange = vi.fn()
    const user = userEvent.setup()
    const { unmount, queryClient } = renderWithProviders(
      <ResourceCategoryFilter value="ALL" selectedName="" onChange={onChange} />
    )
    await user.click(
      screen.getByRole("combobox", { name: "Filter resources by category" })
    )
    await screen.findByRole("option", { name: "Category 1" })
    expect(screen.queryByRole("textbox")).not.toBeInTheDocument()
    expect(pages).toEqual([1])
    await user.click(
      screen.getByRole("button", { name: "Load more categories" })
    )
    await user.click(await screen.findByRole("option", { name: "Category 2" }))
    expect(pages).toEqual([1, 2])
    expect(onChange).toHaveBeenCalledWith("category-2", "Category 2")
    unmount()
    queryClient.clear()
  })

  it("loads the manager's filtered resource page through authenticated transport", async () => {
    let query: URLSearchParams | undefined
    let bearer: string | null = null
    server.use(
      http.get(`${origin}/api/v1/resources`, ({ request }) => {
        query = new URL(request.url).searchParams
        bearer = request.headers.get("authorization")
        return HttpResponse.json({
          data: [resource],
          meta: { page: 2, page_size: 10, total: 1, has_next: false },
        })
      })
    )
    const queryClient = createTestQueryClient()
    const { result } = renderHook(() => useManagedResources(filters), {
      wrapper: ({ children }) => (
        <QueryClientProvider client={queryClient}>
          {children}
        </QueryClientProvider>
      ),
    })

    await waitFor(() => expect(result.current.isSuccess).toBe(true))
    expect(result.current.data?.data[0].name).toBe("Safety Guide")
    expect(query?.get("page")).toBe("2")
    expect(query?.get("search")).toBe("safety")
    expect(query?.get("category_id")).toBe("category-1")
    expect(query?.get("status")).toBe("ACTIVE")
    expect(query?.get("material_type")).toBe("ANY")
    expect(bearer).toBe("Bearer synthetic-access")
    queryClient.clear()
  })

  it("loads categories one page at a time and starts a new search on page one", async () => {
    const requests: Array<{
      page: number
      search: string
      pageSize: string | null
    }> = []
    server.use(
      http.get(`${origin}/api/v1/resources/categories`, ({ request }) => {
        const params = new URL(request.url).searchParams
        const page = Number(params.get("page"))
        const search = params.get("search") ?? ""
        requests.push({ page, search, pageSize: params.get("page_size") })
        return HttpResponse.json({
          success: true,
          data:
            search === "missing"
              ? []
              : [{ id: `category-${page}`, name: `Category ${page}` }],
          meta: {
            page,
            page_size: 20,
            total_items: search === "missing" ? 0 : 21,
            total_pages: search === "missing" ? 0 : 2,
            has_next: page === 1 && !search,
            has_previous: page > 1,
          },
        })
      })
    )
    const queryClient = createTestQueryClient()
    const { result, rerender, unmount } = renderHook(
      ({ search }) => useResourceFilterCategories(search),
      {
        initialProps: { search: "" },
        wrapper: ({ children }) => (
          <QueryClientProvider client={queryClient}>
            {children}
          </QueryClientProvider>
        ),
      }
    )
    await waitFor(() => {
      expect(result.current.isSuccess).toBe(true)
      expect(result.current.isFetching).toBe(false)
      expect(result.current.hasNextPage).toBe(true)
    })
    expect(requests).toEqual([{ page: 1, search: "", pageSize: "20" }])
    await act(async () => {
      await result.current.fetchNextPage()
    })
    expect(requests.at(-1)?.page).toBe(2)
    await waitFor(() =>
      expect(
        result.current.data?.pages
          .flatMap((page) => page.data)
          .map((row) => row.id)
      ).toEqual(["category-1", "category-2"])
    )
    expect(result.current.hasNextPage).toBe(false)
    rerender({ search: "missing" })
    await waitFor(() => expect(result.current.isSuccess).toBe(true))
    expect(requests.at(-1)).toEqual({
      page: 1,
      search: "missing",
      pageSize: "20",
    })
    expect(result.current.data?.pages).toHaveLength(1)
    expect(result.current.data?.pages[0].data).toEqual([])
    unmount()
    queryClient.clear()
  })

  it("publishes a draft using current server data", async () => {
    let updateBody: unknown
    server.use(
      http.get(`${origin}/api/v1/resources/resource-1`, () =>
        HttpResponse.json({ data: resource })
      ),
      http.patch(
        `${origin}/api/v1/resources/resource-1`,
        async ({ request }) => {
          updateBody = await request.json()
          return HttpResponse.json({ data: { ...resource, status: "ACTIVE" } })
        }
      )
    )

    await expect(setResourceActive("resource-1", true)).resolves.toMatchObject({
      status: "ACTIVE",
    })
    expect(updateBody).toMatchObject({
      name: "Safety Guide",
      resource_category_id: "category-1",
      access_all: false,
      role_ids: ["role-1"],
      status: "ACTIVE",
    })
  })

  it("does not update an archived resource before restoration", async () => {
    let patches = 0
    server.use(
      http.get(`${origin}/api/v1/resources/resource-1`, () =>
        HttpResponse.json({ data: { ...resource, status: "ARCHIVED" } })
      ),
      http.patch(`${origin}/api/v1/resources/resource-1`, () => {
        patches += 1
        return HttpResponse.json({ data: resource })
      })
    )

    await expect(setResourceActive("resource-1", true)).rejects.toThrow(
      "Restore the resource"
    )
    expect(patches).toBe(0)
  })
})
