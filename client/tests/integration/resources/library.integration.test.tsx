import { renderHook, waitFor } from "@testing-library/react"
import { QueryClientProvider } from "@tanstack/react-query"
import { http, HttpResponse } from "msw/http"
import { beforeEach, describe, expect, it } from "vitest"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { setResourceActive } from "@/features/resources/api/resources-api"
import { useManagedResources } from "@/features/resources/hooks/use-resources"
import type {
  ManagedResource,
  ResourceFilters,
} from "@/features/resources/types/resource"
import { createTestQueryClient } from "@/tests/render"
import { server } from "@/tests/mocks/server"

const origin = "https://api.vmis.test"
const filters: ResourceFilters = {
  page: 2,
  search: "safety",
  status: "ACTIVE",
  category_id: "category-1",
  sort_by: "resource_date",
  sort_order: "desc",
}
const resource: ManagedResource = {
  id: "resource-1",
  name: "Safety Guide",
  category: { id: "category-1", name: "Guides" },
  resource_date: "2026-10-01",
  status: "DRAFT",
  access_label: "Assigned roles",
  attachment_count: 0,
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
    expect(bearer).toBe("Bearer synthetic-access")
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
