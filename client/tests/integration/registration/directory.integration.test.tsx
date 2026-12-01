import { act, renderHook, waitFor } from "@testing-library/react"
import { QueryClientProvider } from "@tanstack/react-query"
import { http, HttpResponse } from "msw/http"
import { describe, expect, it } from "vitest"
import { useRegistrationOptions } from "@/features/registration/hooks/use-registration-options"
import { useRegistrationDirectory } from "@/features/registration/hooks/use-registration-directory"
import { createTestQueryClient } from "@/tests/render"
import { server } from "@/tests/mocks/server"

const origin = "https://api.vmis.test"

function paged(data: unknown[], page: number, hasNext = false) {
  return HttpResponse.json({
    data,
    meta: { page, page_size: 100, total: data.length, has_next: hasNext },
  })
}

describe("public registration directory", () => {
  it("loads only onboarding options for multiple policy consumers", async () => {
    let requests = 0
    server.use(
      http.get(`${origin}/api/v1/onboarding/options`, () => {
        requests++
        return HttpResponse.json({
          data: { membership_requires_verification: true },
        })
      })
    )
    const queryClient = createTestQueryClient()
    const { result, unmount } = renderHook(
      () => ({
        first: useRegistrationOptions(),
        second: useRegistrationOptions(),
      }),
      {
        wrapper: ({ children }) => (
          <QueryClientProvider client={queryClient}>
            {children}
          </QueryClientProvider>
        ),
      }
    )

    await waitFor(() => expect(result.current.first.isSuccess).toBe(true))
    expect(result.current.second.data?.membership_requires_verification).toBe(
      true
    )
    expect(requests).toBe(1)
    unmount()
    queryClient.clear()
  })

  it("combines paginated countries and catalogs with Bhutan districts", async () => {
    const countryPages: string[] = []
    server.use(
      http.get(`${origin}/api/v1/locations/countries`, ({ request }) => {
        const page = new URL(request.url).searchParams.get("page") ?? ""
        countryPages.push(page)
        return page === "1"
          ? paged([{ id: "bhutan", is_bhutan: true, name: "Bhutan" }], 1, true)
          : paged([{ id: "india", is_bhutan: false, name: "India" }], 2)
      }),
      http.get(`${origin}/api/v1/organization-types`, () =>
        HttpResponse.json({ data: [{ id: "type-1", name: "School" }] })
      ),
      http.get(`${origin}/api/v1/onboarding/options`, () =>
        HttpResponse.json({ data: { consent_policy: "UNDER_AGE" } })
      ),
      http.get(`${origin}/api/v1/public/qualifications`, () =>
        paged([{ id: "qualification-1", name: "Secondary" }], 1)
      ),
      http.get(`${origin}/api/v1/locations/areas`, ({ request }) => {
        expect(new URL(request.url).searchParams.get("country_id")).toBe(
          "bhutan"
        )
        return paged([{ id: "district-1", name: "Thimphu" }], 1)
      })
    )
    const queryClient = createTestQueryClient()
    // Consume query fields during render, as UI components do, to track refetch notifications.
    const { result } = renderHook(() => ({ ...useRegistrationDirectory() }), {
      wrapper: ({ children }) => (
        <QueryClientProvider client={queryClient}>
          {children}
        </QueryClientProvider>
      ),
    })

    await waitFor(() => expect(result.current.isSuccess).toBe(true))
    expect(result.current.data).toMatchObject({
      countries: [{ id: "bhutan" }, { id: "india" }],
      districts: [{ id: "district-1" }],
      qualifications: [{ id: "qualification-1" }],
      organizationTypes: [{ id: "type-1" }],
      policies: { consent_policy: "UNDER_AGE" },
    })
    expect(countryPages).toEqual(["1", "2"])
    queryClient.clear()
  })

  it("reports a catalog failure and succeeds after refetch", async () => {
    let fail = true
    server.use(
      http.get(`${origin}/api/v1/locations/countries`, () => paged([], 1)),
      http.get(`${origin}/api/v1/organization-types`, () =>
        HttpResponse.json({ data: [] })
      ),
      http.get(`${origin}/api/v1/onboarding/options`, () =>
        HttpResponse.json({ data: { consent_policy: "NONE" } })
      ),
      http.get(`${origin}/api/v1/public/qualifications`, () =>
        fail
          ? HttpResponse.json(
              { detail: "Catalog unavailable" },
              { status: 503 }
            )
          : paged([], 1)
      )
    )
    const queryClient = createTestQueryClient()
    // Consume query fields during render, as UI components do, to track refetch notifications.
    const { result } = renderHook(() => ({ ...useRegistrationDirectory() }), {
      wrapper: ({ children }) => (
        <QueryClientProvider client={queryClient}>
          {children}
        </QueryClientProvider>
      ),
    })

    await waitFor(() => expect(result.current.isError).toBe(true))
    expect(result.current.error?.message).toBe("Catalog unavailable")
    fail = false
    await act(async () => {
      const refreshed = await result.current.refetch()
      expect(refreshed.error?.message).toBeUndefined()
    })
    await waitFor(() => expect(result.current.isSuccess).toBe(true))
    queryClient.clear()
  })
})
