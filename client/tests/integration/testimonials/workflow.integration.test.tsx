import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react"
import { focusManager, QueryClientProvider } from "@tanstack/react-query"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"

import { setAccessToken } from "@/features/auth/lib/access-token"
import { ScrollingTestimonialsSection } from "@/features/landing/components/scrolling-testimonials-section"
import { TestimonialDetailPage } from "@/features/testimonials/pages/testimonial-detail-page"
import { TestimonialsPage } from "@/features/testimonials/pages/testimonials-page"
import type {
  Testimonial,
  TestimonialStatus,
} from "@/features/testimonials/types/testimonial"
import { server } from "@/tests/mocks/server"
import { createTestQueryClient, renderWithProviders } from "@/tests/render"

const origin = "https://api.vmis.test"
const navigation = vi.hoisted(() => ({ replace: vi.fn() }))
vi.mock("next/navigation", () => ({ useRouter: () => navigation }))
const record: Testimonial = {
  id: "story-1",
  submitter_user_id: "volunteer-1",
  submitter_name: "Sonam Tester",
  submitter_email: "private@example.test",
  user_type: "Volunteer",
  title: "Community cleanup",
  related_activity: null,
  status: "PENDING",
  created_at: "2026-11-05T06:00:00Z",
  updated_at: "2026-11-05T06:00:00Z",
  published_at: null,
  experience_description: "<strong>We helped our community.</strong>",
  lessons_learned: "Teamwork matters.",
  status_changed_by_user_id: null,
  status_changed_by_name: null,
  status_changed_at: null,
  status_events: [],
}

function page(data: unknown[], total = data.length) {
  return {
    data,
    meta: {
      page: 1,
      page_size: 10,
      total_items: total,
      total_pages: Math.ceil(total / 10),
      has_next: total > 10,
      has_previous: false,
    },
  }
}

function identity(...permissions: string[]) {
  setAccessToken("synthetic-testimonial-access")
  server.use(
    http.get(`${origin}/api/v1/auth/me`, () =>
      HttpResponse.json({ data: { id: "actor-1", permissions } })
    )
  )
}

beforeEach(() => {
  navigation.replace.mockReset()
  vi.stubGlobal(
    "IntersectionObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    }
  )
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    }
  )
  vi.stubGlobal(
    "matchMedia",
    vi.fn().mockImplementation(() => ({
      matches: true,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    }))
  )
})

afterEach(() => focusManager.setFocused(undefined))

describe("testimonial submission and moderation with real components and transport", () => {
  it("validates required fields, retains a failed draft, and refreshes the personal list on success", async () => {
    identity("testimonials.read_own", "testimonials.create_own")
    const bodies: unknown[] = []
    let submitted = false
    let fail = true
    server.use(
      http.get(`${origin}/api/v1/testimonials`, () =>
        HttpResponse.json(page(submitted ? [record] : []))
      ),
      http.post(`${origin}/api/v1/testimonials`, async ({ request }) => {
        bodies.push(await request.json())
        if (fail)
          return HttpResponse.json(
            { detail: "Submission temporarily unavailable" },
            { status: 503 }
          )
        submitted = true
        return HttpResponse.json({ data: record }, { status: 201 })
      })
    )
    renderWithProviders(<TestimonialsPage view="own" />)
    expect(await screen.findByText("No submissions yet")).toBeVisible()
    const user = userEvent.setup()
    expect(
      screen.getAllByRole("button", { name: "Submit testimonial" })
    ).toHaveLength(1)
    await user.click(screen.getByRole("button", { name: "Submit testimonial" }))
    const title = screen.getByRole("textbox", { name: "Testimonial Title" })
    const experience = screen.getByRole("textbox", {
      name: "Experience / Description",
    })
    const lessons = screen.getByRole("textbox", { name: "Lessons Learned" })
    expect(title).toBeRequired()
    expect(experience).toBeRequired()
    expect(lessons).toBeRequired()
    expect(
      screen.getByLabelText("Related Activity (optional)")
    ).not.toBeRequired()
    await user.type(title, "   ")
    await user.type(experience, " Helping together ")
    await user.type(lessons, " Teamwork ")
    await user.click(screen.getByRole("button", { name: "Submit" }))
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Title, experience, and lessons learned are required."
    )
    expect(bodies).toHaveLength(0)
    await user.clear(title)
    await user.type(title, " Community cleanup ")
    await user.click(screen.getByRole("button", { name: "Submit" }))
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Submission temporarily unavailable"
    )
    expect(title).toHaveValue(" Community cleanup ")
    expect(experience).toHaveValue(" Helping together ")
    fail = false
    await user.click(screen.getByRole("button", { name: "Submit" }))
    expect(
      await screen.findByRole("link", {
        name: "Community cleanup",
      })
    ).toHaveAttribute("href", "/dashboard/testimonials/mine/story-1")
    expect(
      screen.queryByRole("textbox", { name: "Testimonial Title" })
    ).not.toBeInTheDocument()
    await user.click(screen.getByRole("button", { name: "Submit testimonial" }))
    expect(
      screen.getByRole("textbox", { name: "Testimonial Title" })
    ).toHaveValue("")
    expect(
      screen.getByRole("textbox", { name: "Lessons Learned" })
    ).toHaveValue("")
    await user.click(screen.getByRole("button", { name: "Cancel" }))
    expect(bodies).toEqual(
      Array(2).fill({
        title: "Community cleanup",
        related_activity: null,
        experience_description: "Helping together",
        lessons_learned: "Teamwork",
      })
    )
  })

  it("uses the existing editor and returns to the filtered list on cancel", async () => {
    identity("testimonials.read_own", "testimonials.create_own")
    server.use(
      http.get(`${origin}/api/v1/testimonials`, ({ request }) =>
        HttpResponse.json(
          page(new URL(request.url).searchParams.has("status") ? [] : [record])
        )
      )
    )
    renderWithProviders(<TestimonialsPage view="own" />)
    await screen.findByRole("link", { name: "Community cleanup" })
    const user = userEvent.setup()
    await user.click(screen.getByRole("combobox", { name: "Status" }))
    await user.click(await screen.findByRole("option", { name: "Rejected" }))
    expect(
      await screen.findByRole("heading", { name: "No matching results" })
    ).toBeVisible()
    expect(
      screen.getAllByRole("button", { name: "Submit testimonial" })
    ).toHaveLength(1)
    await user.click(screen.getByRole("button", { name: "Submit testimonial" }))
    expect(
      screen.getByRole("heading", { name: "Submit a Testimonial" })
    ).toHaveFocus()
    await user.type(
      screen.getByRole("textbox", { name: "Testimonial Title" }),
      "Cancelled draft"
    )
    await user.click(screen.getByRole("button", { name: "Cancel" }))
    expect(
      await screen.findByRole("heading", { name: "No matching results" })
    ).toBeVisible()
    expect(screen.getByRole("combobox", { name: "Status" })).toHaveTextContent(
      "Rejected"
    )
  })

  it("publishes to the anonymous landing section and removes the story after unpublishing", async () => {
    identity(
      "testimonials.read_all",
      "testimonials.publish",
      "testimonials.reject",
      "testimonials.unpublish"
    )
    let current = { ...record }
    let publicAuth: string | null | undefined
    server.use(
      http.get(`${origin}/api/v1/admin/testimonials/story-1`, () =>
        HttpResponse.json({ data: current })
      ),
      http.get(`${origin}/api/v1/public/testimonials`, ({ request }) => {
        publicAuth = request.headers.get("Authorization")
        return HttpResponse.json(
          page(
            current.status === "PUBLISHED"
              ? [
                  {
                    id: current.id,
                    quote: current.experience_description,
                    name: current.submitter_name,
                    role: current.user_type,
                  },
                ]
              : []
          )
        )
      }),
      http.post(
        `${origin}/api/v1/admin/testimonials/story-1/:action`,
        ({ params }) => {
          const status: TestimonialStatus =
            params.action === "publish" ? "PUBLISHED" : "UNPUBLISHED"
          current = { ...current, status, published_at: "2026-11-05T07:00:00Z" }
          return HttpResponse.json({ data: current })
        }
      )
    )
    const { container } = renderWithProviders(
      <>
        <TestimonialDetailPage id="story-1" />
        <ScrollingTestimonialsSection />
      </>
    )
    expect(
      await screen.findByText(
        "Volunteer stories will appear here once published."
      )
    ).toBeVisible()
    await userEvent
      .setup()
      .click(await screen.findByRole("button", { name: "Publish" }))
    const landing = within(
      container.querySelector("#testimonials") as HTMLElement
    )
    await waitFor(() =>
      expect(
        landing.getAllByText(record.experience_description).length
      ).toBeGreaterThan(0)
    )
    expect(landing.getAllByText("Sonam Tester").length).toBeGreaterThan(0)
    expect(landing.queryByText(record.submitter_email)).not.toBeInTheDocument()
    expect(landing.queryByText(record.lessons_learned)).not.toBeInTheDocument()
    expect(container.querySelector("blockquote strong")).toBeNull()
    expect(publicAuth).toBeNull()
    expect(
      screen.queryByRole("button", { name: "Publish" })
    ).not.toBeInTheDocument()
    expect(
      screen.getByRole("link", { name: "View landing page" })
    ).toHaveAttribute("href", "/#testimonials")
    expect(
      screen.getByText(
        "Selected for the landing page. To remove it, choose Other actions, then Unpublish."
      )
    ).toBeVisible()
    await userEvent
      .setup()
      .click(screen.getByRole("button", { name: "Other actions" }))
    expect(
      screen.queryByRole("menuitem", { name: "Reject" })
    ).not.toBeInTheDocument()
    await userEvent
      .setup()
      .click(await screen.findByRole("menuitem", { name: "Unpublish" }))
    expect(
      await landing.findByText(
        "Volunteer stories will appear here once published."
      )
    ).toBeVisible()
    expect(
      landing.queryByText(record.experience_description)
    ).not.toBeInTheDocument()
    expect(
      screen.queryByRole("link", { name: "View landing page" })
    ).not.toBeInTheDocument()
    expect(
      screen.getByText(
        "Removed from the landing page. Publish it again to show it."
      )
    ).toBeVisible()
  })

  it.each([
    [
      "PENDING",
      "Awaiting administrator review. Your testimonial is not public yet.",
    ],
    [
      "PUBLISHED",
      "Your testimonial is published and selected for the landing page.",
    ],
    [
      "REJECTED",
      "This testimonial was rejected and is not shown on the landing page.",
    ],
    ["UNPUBLISHED", "Your testimonial has been removed from the landing page."],
  ] as const)(
    "explains %s to its submitter without exposing moderation controls",
    async (status, message) => {
      identity(
        "testimonials.read_own",
        "testimonials.publish",
        "testimonials.reject",
        "testimonials.unpublish"
      )
      server.use(
        http.get(`${origin}/api/v1/testimonials/story-1`, () =>
          HttpResponse.json({ data: { ...record, status } })
        )
      )
      renderWithProviders(<TestimonialDetailPage id="story-1" view="own" />)
      expect(await screen.findByText(message)).toBeVisible()
      expect(
        screen.queryByRole("button", { name: "Publish" })
      ).not.toBeInTheDocument()
      expect(
        screen.queryByRole("button", { name: "Other actions" })
      ).not.toBeInTheDocument()
      if (status === "PUBLISHED")
        expect(
          screen.getByRole("link", { name: "View landing page" })
        ).toHaveAttribute("href", "/#testimonials")
      else
        expect(
          screen.queryByRole("link", { name: "View landing page" })
        ).not.toBeInTheDocument()
    }
  )

  it("refreshes new submissions, owner decisions and public stories after returning from another session", async () => {
    identity("testimonials.read_all", "testimonials.read_own")
    let submitted = false
    let current = { ...record }
    server.use(
      http.get(`${origin}/api/v1/admin/testimonials`, () =>
        HttpResponse.json(page(submitted ? [current] : []))
      ),
      http.get(`${origin}/api/v1/testimonials/story-1`, () =>
        HttpResponse.json({ data: current })
      ),
      http.get(`${origin}/api/v1/public/testimonials`, () =>
        HttpResponse.json(
          page(
            current.status === "PUBLISHED"
              ? [
                  {
                    id: current.id,
                    name: current.submitter_name,
                    role: current.user_type,
                    quote: current.experience_description,
                  },
                ]
              : []
          )
        )
      )
    )
    const queryClient = createTestQueryClient()
    // An intentionally fresh cache proves focus refresh works before normal staleness.
    queryClient.setDefaultOptions({
      ...queryClient.getDefaultOptions(),
      queries: { retry: false, gcTime: 0, staleTime: Infinity },
    })
    const { container, unmount } = render(
      <QueryClientProvider client={queryClient}>
        <TestimonialsPage />
        <TestimonialDetailPage id="story-1" view="own" />
        <ScrollingTestimonialsSection />
      </QueryClientProvider>
    )
    expect(await screen.findByText("No testimonials yet")).toBeVisible()
    expect(
      await screen.findByText(
        "Awaiting administrator review. Your testimonial is not public yet."
      )
    ).toBeVisible()
    const landing = within(
      container.querySelector("#testimonials") as HTMLElement
    )
    expect(
      await landing.findByText(
        "Volunteer stories will appear here once published."
      )
    ).toBeVisible()
    const refocus = async () => {
      await act(async () => {
        focusManager.setFocused(false)
        focusManager.setFocused(true)
      })
    }
    submitted = true
    await refocus()
    expect(
      await screen.findByRole("link", { name: "Community cleanup" })
    ).toBeVisible()
    current = { ...current, status: "PUBLISHED" }
    await refocus()
    expect(
      await screen.findByText(
        "Your testimonial is published and selected for the landing page."
      )
    ).toBeVisible()
    await waitFor(() =>
      expect(
        landing.getAllByText(record.experience_description).length
      ).toBeGreaterThan(0)
    )
    current = { ...current, status: "UNPUBLISHED" }
    await refocus()
    expect(
      await screen.findByText(
        "Your testimonial has been removed from the landing page."
      )
    ).toBeVisible()
    expect(
      await landing.findByText(
        "Volunteer stories will appear here once published."
      )
    ).toBeVisible()
    expect(
      landing.queryByText(record.experience_description)
    ).not.toBeInTheDocument()
    unmount()
    queryClient.clear()
  })

  it("shows a failed moderation action without changing the displayed status", async () => {
    identity("testimonials.read_all", "testimonials.publish")
    server.use(
      http.get(`${origin}/api/v1/admin/testimonials/story-1`, () =>
        HttpResponse.json({ data: record })
      ),
      http.post(`${origin}/api/v1/admin/testimonials/story-1/publish`, () =>
        HttpResponse.json(
          { detail: "Review conflict; reload and try again" },
          { status: 409 }
        )
      )
    )
    renderWithProviders(<TestimonialDetailPage id="story-1" />)
    await userEvent
      .setup()
      .click(await screen.findByRole("button", { name: "Publish" }))
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Review conflict"
    )
    expect(screen.getByText("Pending", { exact: true })).toBeVisible()
    expect(screen.getByRole("button", { name: "Publish" })).toBeEnabled()
  })

  it("keeps moderation controls hidden for a read-only reviewer", async () => {
    identity("testimonials.read_all")
    server.use(
      http.get(`${origin}/api/v1/admin/testimonials/story-1`, () =>
        HttpResponse.json({ data: record })
      )
    )
    renderWithProviders(<TestimonialDetailPage id="story-1" />)
    expect(
      await screen.findByText("You have view-only access to this testimonial.")
    ).toBeVisible()
    expect(
      screen.queryByRole("button", { name: "Publish" })
    ).not.toBeInTheDocument()
    expect(
      screen.queryByRole("button", { name: "Other actions" })
    ).not.toBeInTheDocument()
  })

  it("reloads the authoritative decision after another admin has already published", async () => {
    identity(
      "testimonials.read_all",
      "testimonials.publish",
      "testimonials.unpublish"
    )
    let current = { ...record }
    let attempts = 0
    server.use(
      http.get(`${origin}/api/v1/admin/testimonials/story-1`, () =>
        HttpResponse.json({ data: current })
      ),
      http.post(`${origin}/api/v1/admin/testimonials/story-1/publish`, () => {
        attempts += 1
        current = { ...current, status: "PUBLISHED" }
        return HttpResponse.json(
          { detail: "Testimonial is already published" },
          { status: 409 }
        )
      })
    )
    renderWithProviders(<TestimonialDetailPage id="story-1" />)
    await userEvent
      .setup()
      .click(await screen.findByRole("button", { name: "Publish" }))
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Testimonial is already published"
    )
    expect(
      await screen.findByText(
        "Selected for the landing page. To remove it, choose Other actions, then Unpublish."
      )
    ).toBeVisible()
    expect(
      screen.getByRole("link", { name: "View landing page" })
    ).toHaveAttribute("href", "/#testimonials")
    expect(
      screen.queryByRole("button", { name: "Publish" })
    ).not.toBeInTheDocument()
    expect(attempts).toBe(1)
  })

  it("sends administrator filters and resets pagination when filtering", async () => {
    identity("testimonials.read_all")
    const requests: URLSearchParams[] = []
    server.use(
      http.get(`${origin}/api/v1/admin/testimonials`, ({ request }) => {
        requests.push(new URL(request.url).searchParams)
        return HttpResponse.json(page([record], 21))
      })
    )
    renderWithProviders(<TestimonialsPage />)
    await screen.findByRole("link", { name: "Community cleanup" })
    const user = userEvent.setup()
    await user.click(screen.getByRole("button", { name: "Go to next page" }))
    await waitFor(() => expect(requests.at(-1)?.get("page")).toBe("2"))
    fireEvent.change(screen.getByLabelText("Submitted from"), {
      target: { value: "2026-11-05" },
    })
    fireEvent.change(screen.getByLabelText("Submitted to"), {
      target: { value: "2026-11-06" },
    })
    await waitFor(() =>
      expect(requests.at(-1)?.get("submitted_to")).toBe(
        "2026-11-06T23:59:59.999999+06:00"
      )
    )
    expect(requests.at(-1)?.get("page")).toBe("1")
    expect(requests.at(-1)?.get("submitted_from")).toBe(
      "2026-11-05T00:00:00+06:00"
    )
    await user.click(screen.getByRole("combobox", { name: "Status" }))
    await user.click(await screen.findByRole("option", { name: "Pending" }))
    await waitFor(() => expect(requests.at(-1)?.get("status")).toBe("PENDING"))
    await user.type(
      screen.getByRole("textbox", { name: "Search testimonials" }),
      "cleanup"
    )
    await waitFor(() => expect(requests.at(-1)?.get("search")).toBe("cleanup"))
    await user.type(screen.getByLabelText("Related activity"), "recycling")
    await waitFor(() =>
      expect(requests.at(-1)?.get("related_activity")).toBe("recycling")
    )
    await user.click(screen.getByRole("combobox", { name: "User Type" }))
    await user.click(await screen.findByRole("option", { name: "Volunteer" }))
    await waitFor(() =>
      expect(requests.at(-1)?.get("user_type")).toBe("VOLUNTEER")
    )
    await user.click(screen.getByRole("button", { name: "Go to next page" }))
    await waitFor(() => expect(requests.at(-1)?.get("page")).toBe("2"))
    const dateHeader = screen.getByRole("columnheader", { name: /Submitted/ })
    expect(dateHeader).toHaveAttribute("aria-sort", "descending")
    await user.click(
      within(dateHeader).getByRole("button", {
        name: "Sort by Submitted ascending",
      })
    )
    await waitFor(() => expect(requests.at(-1)?.get("sort_order")).toBe("asc"))
    expect(requests.at(-1)?.get("page")).toBe("1")
    expect(
      await screen.findByRole("columnheader", { name: /Submitted/ })
    ).toHaveAttribute("aria-sort", "ascending")
    await user.click(screen.getByRole("button", { name: "Clear filters" }))
    await waitFor(() =>
      expect(Object.fromEntries(requests.at(-1)!)).toEqual({
        page: "1",
        page_size: "10",
        search: "",
        sort_order: "desc",
      })
    )
    expect(screen.getByLabelText("Submitted from")).toHaveValue("")
    expect(screen.getByLabelText("Submitted to")).toHaveValue("")
    expect(screen.getByLabelText("Related activity")).toHaveValue("")
    expect(screen.getByRole("combobox", { name: "Status" })).toHaveTextContent(
      "Status"
    )
    expect(
      screen.queryByRole("button", { name: "Clear filters" })
    ).not.toBeInTheDocument()
  })

  it("clears personal status filters from a filtered empty result", async () => {
    identity("testimonials.read_own")
    const requests: URLSearchParams[] = []
    server.use(
      http.get(`${origin}/api/v1/testimonials`, ({ request }) => {
        const params = new URL(request.url).searchParams
        requests.push(params)
        return HttpResponse.json(page(params.has("status") ? [] : [record]))
      })
    )
    renderWithProviders(<TestimonialsPage view="own" />)
    await screen.findByRole("link", { name: "Community cleanup" })
    const user = userEvent.setup()
    await user.click(screen.getByRole("combobox", { name: "Status" }))
    await user.click(await screen.findByRole("option", { name: "Rejected" }))
    await waitFor(() => expect(requests.at(-1)?.get("status")).toBe("REJECTED"))
    const clear = await screen.findByRole("button", { name: "Clear filters" })
    expect(
      screen.getAllByRole("button", { name: "Clear filters" })
    ).toHaveLength(1)
    await user.click(clear)
    expect(
      await screen.findByRole("link", { name: "Community cleanup" })
    ).toBeVisible()
    expect(requests.at(-1)?.has("status")).toBe(false)
    expect(requests.at(-1)?.get("page")).toBe("1")
  })

  it("filters personal submissions by activity while preserving status and resetting the page", async () => {
    identity("testimonials.read_own")
    const requests: URLSearchParams[] = []
    server.use(
      http.get(`${origin}/api/v1/testimonials`, ({ request }) => {
        requests.push(new URL(request.url).searchParams)
        return HttpResponse.json(page([record], 21))
      })
    )
    renderWithProviders(<TestimonialsPage view="own" />)
    await screen.findByRole("link", { name: "Community cleanup" })
    const user = userEvent.setup()
    await user.click(screen.getByRole("combobox", { name: "Status" }))
    await user.click(await screen.findByRole("option", { name: "Pending" }))
    await user.click(screen.getByRole("button", { name: "Go to next page" }))
    await waitFor(() => expect(requests.at(-1)?.get("page")).toBe("2"))
    await user.type(screen.getByLabelText("Related activity"), " 100%_cleanup ")
    await waitFor(() =>
      expect(requests.at(-1)?.get("related_activity")).toBe("100%_cleanup")
    )
    expect(requests.at(-1)?.get("status")).toBe("PENDING")
    expect(requests.at(-1)?.get("page")).toBe("1")
    expect(requests.at(-1)?.has("user_type")).toBe(false)
    await user.click(screen.getByRole("button", { name: "Clear filters" }))
    await waitFor(() =>
      expect(requests.at(-1)?.has("related_activity")).toBe(false)
    )
    expect(screen.getByLabelText("Related activity")).toHaveValue("")
    expect(requests.at(-1)?.has("status")).toBe(false)
  })

  it("handles an anonymous public failure and retry without sample quotes", async () => {
    let fail = true
    server.use(
      http.get(`${origin}/api/v1/public/testimonials`, () =>
        fail
          ? HttpResponse.json({ detail: "Unavailable" }, { status: 403 })
          : HttpResponse.json(
              page([
                {
                  id: "public-1",
                  quote: "A real published story",
                  name: "Published Author",
                  role: "Volunteer",
                },
              ])
            )
      )
    )
    renderWithProviders(<ScrollingTestimonialsSection />)
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Testimonials could not be loaded."
    )
    fail = false
    await userEvent
      .setup()
      .click(screen.getByRole("button", { name: "Retry testimonials" }))
    await waitFor(() =>
      expect(
        screen.getAllByText("A real published story").length
      ).toBeGreaterThan(0)
    )
    expect(screen.queryByRole("alert")).not.toBeInTheDocument()
  })

  it.each(["PENDING", "PUBLISHED", "REJECTED", "UNPUBLISHED"] as const)(
    "confirms owner withdrawal from %s and refreshes the list, details and public section",
    async (status) => {
      identity("testimonials.read_own", "testimonials.withdraw_own")
      let current: Testimonial = { ...record, status }
      let withdrawals = 0
      server.use(
        http.get(`${origin}/api/v1/testimonials`, () =>
          HttpResponse.json(page([current]))
        ),
        http.get(`${origin}/api/v1/testimonials/story-1`, () =>
          HttpResponse.json({ data: current })
        ),
        http.get(`${origin}/api/v1/public/testimonials`, () =>
          HttpResponse.json(
            page(
              current.status === "PUBLISHED"
                ? [
                    {
                      id: current.id,
                      quote: current.experience_description,
                      name: current.submitter_name,
                      role: current.user_type,
                    },
                  ]
                : []
            )
          )
        ),
        http.post(
          `${origin}/api/v1/testimonials/story-1/withdraw`,
          ({ request }) => {
            expect(request.headers.get("Authorization")).toBe(
              "Bearer synthetic-testimonial-access"
            )
            withdrawals++
            current = { ...current, status: "WITHDRAWN" }
            return HttpResponse.json({ data: current })
          }
        )
      )
      renderWithProviders(
        <>
          <section aria-label="Owner details">
            <TestimonialDetailPage id="story-1" view="own" />
          </section>
          <section aria-label="Personal list">
            <TestimonialsPage view="own" />
          </section>
          <ScrollingTestimonialsSection />
        </>
      )
      const user = userEvent.setup()
      await user.click(
        await screen.findByRole("button", { name: "Withdraw testimonial" })
      )
      let dialog = within(await screen.findByRole("alertdialog"))
      expect(
        dialog.getByText(/submission and review history will be retained/)
      ).toBeVisible()
      await user.click(dialog.getByRole("button", { name: "Cancel" }))
      expect(withdrawals).toBe(0)
      await user.click(
        screen.getByRole("button", { name: "Withdraw testimonial" })
      )
      dialog = within(await screen.findByRole("alertdialog"))
      await user.click(
        dialog.getByRole("button", { name: "Withdraw testimonial" })
      )
      await waitFor(() =>
        expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument()
      )
      const details = within(
        screen.getByRole("region", { name: "Owner details" })
      )
      const list = within(screen.getByRole("region", { name: "Personal list" }))
      expect(
        await details.findByText("Withdrawn", { exact: true })
      ).toBeVisible()
      expect(await list.findByText("Withdrawn", { exact: true })).toBeVisible()
      expect(
        await screen.findByText(
          "Volunteer stories will appear here once published."
        )
      ).toBeVisible()
      expect(
        screen.queryByRole("button", { name: "Withdraw testimonial" })
      ).not.toBeInTheDocument()
      expect(withdrawals).toBe(1)
    }
  )

  it("keeps the original status and confirmation open after failed withdrawal, then allows retry", async () => {
    identity("testimonials.read_own", "testimonials.withdraw_own")
    let current: Testimonial = { ...record }
    let fail = true
    server.use(
      http.get(`${origin}/api/v1/testimonials/story-1`, () =>
        HttpResponse.json({ data: current })
      ),
      http.post(`${origin}/api/v1/testimonials/story-1/withdraw`, () => {
        if (fail)
          return HttpResponse.json(
            { detail: "Withdrawal temporarily unavailable" },
            { status: 503 }
          )
        current = { ...current, status: "WITHDRAWN" }
        return HttpResponse.json({ data: current })
      })
    )
    renderWithProviders(<TestimonialDetailPage id="story-1" view="own" />)
    const user = userEvent.setup()
    await user.click(
      await screen.findByRole("button", { name: "Withdraw testimonial" })
    )
    const dialog = within(await screen.findByRole("alertdialog"))
    await user.click(
      dialog.getByRole("button", { name: "Withdraw testimonial" })
    )
    expect(await dialog.findByRole("alert")).toHaveTextContent(
      "Withdrawal temporarily unavailable"
    )
    expect(screen.getByText("Pending", { exact: true })).toBeInTheDocument()
    fail = false
    await user.click(
      dialog.getByRole("button", { name: "Withdraw testimonial" })
    )
    expect(await screen.findByText("Withdrawn", { exact: true })).toBeVisible()
    expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument()
  })

  it("hides withdrawal without permission and moderation for withdrawn stories", async () => {
    identity("testimonials.read_own")
    server.use(
      http.get(`${origin}/api/v1/testimonials/story-1`, () =>
        HttpResponse.json({ data: record })
      )
    )
    const own = renderWithProviders(
      <TestimonialDetailPage id="story-1" view="own" />
    )
    await screen.findByText("Pending", { exact: true })
    expect(
      screen.queryByRole("button", { name: "Withdraw testimonial" })
    ).not.toBeInTheDocument()
    own.unmount()
    identity(
      "testimonials.read_all",
      "testimonials.publish",
      "testimonials.reject",
      "testimonials.unpublish",
      "testimonials.withdraw_own"
    )
    server.use(
      http.get(`${origin}/api/v1/admin/testimonials/story-1`, () =>
        HttpResponse.json({ data: { ...record, status: "WITHDRAWN" } })
      )
    )
    renderWithProviders(<TestimonialDetailPage id="story-1" />)
    expect(await screen.findByText("Withdrawn", { exact: true })).toBeVisible()
    expect(
      screen.getByText(/The author withdrew this testimonial/)
    ).toBeVisible()
    for (const name of ["Withdraw testimonial", "Publish", "Other actions"])
      expect(screen.queryByRole("button", { name })).not.toBeInTheDocument()
  })

  it("refreshes the owner decision after another session has already withdrawn", async () => {
    identity("testimonials.read_own", "testimonials.withdraw_own")
    let current: Testimonial = { ...record }
    server.use(
      http.get(`${origin}/api/v1/testimonials/story-1`, () =>
        HttpResponse.json({ data: current })
      ),
      http.post(`${origin}/api/v1/testimonials/story-1/withdraw`, () => {
        current = { ...current, status: "WITHDRAWN" }
        return HttpResponse.json(
          { detail: "Testimonial is already withdrawn" },
          { status: 409 }
        )
      })
    )
    renderWithProviders(<TestimonialDetailPage id="story-1" view="own" />)
    const user = userEvent.setup()
    await user.click(
      await screen.findByRole("button", { name: "Withdraw testimonial" })
    )
    const dialog = within(await screen.findByRole("alertdialog"))
    await user.click(
      dialog.getByRole("button", { name: "Withdraw testimonial" })
    )
    expect(await screen.findByText("Withdrawn", { exact: true })).toBeVisible()
    expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument()
  })

  it.each([
    "PENDING",
    "PUBLISHED",
    "REJECTED",
    "UNPUBLISHED",
    "WITHDRAWN",
  ] as const)(
    "confirms deletion of an owned %s testimonial and returns to the updated personal list",
    async (status) => {
      identity("testimonials.read_own", "testimonials.delete_own")
      const current = { ...record, status }
      let deleted = false
      let requests = 0
      server.use(
        http.get(`${origin}/api/v1/testimonials/story-1`, () =>
          deleted
            ? HttpResponse.json(
                { detail: "Testimonial not found" },
                { status: 404 }
              )
            : HttpResponse.json({ data: current })
        ),
        http.get(`${origin}/api/v1/testimonials`, () =>
          HttpResponse.json(page(deleted ? [] : [current]))
        ),
        http.get(`${origin}/api/v1/public/testimonials`, () =>
          HttpResponse.json(
            page(
              !deleted && status === "PUBLISHED"
                ? [
                    {
                      id: current.id,
                      quote: current.experience_description,
                      name: current.submitter_name,
                      role: current.user_type,
                    },
                  ]
                : []
            )
          )
        ),
        http.delete(`${origin}/api/v1/testimonials/story-1`, ({ request }) => {
          expect(request.headers.get("Authorization")).toBe(
            "Bearer synthetic-testimonial-access"
          )
          requests++
          deleted = true
          return new HttpResponse(null, { status: 204 })
        })
      )
      const listAndPublic = (
        <>
          <TestimonialsPage view="own" />
          <ScrollingTestimonialsSection />
        </>
      )
      const view = renderWithProviders(
        <>
          <TestimonialDetailPage id="story-1" view="own" />
          {listAndPublic}
        </>
      )
      navigation.replace.mockImplementation(() => view.rerender(listAndPublic))
      const user = userEvent.setup()
      await user.click(
        await screen.findByRole("button", { name: "Other actions" })
      )
      await user.click(
        await screen.findByRole("menuitem", { name: "Delete testimonial" })
      )
      let dialog = within(await screen.findByRole("alertdialog"))
      expect(
        dialog.getByText(
          /Administrators will retain the submission and review history/
        )
      ).toBeVisible()
      await user.click(dialog.getByRole("button", { name: "Cancel" }))
      expect(requests).toBe(0)
      await user.click(screen.getByRole("button", { name: "Other actions" }))
      await user.click(
        await screen.findByRole("menuitem", { name: "Delete testimonial" })
      )
      dialog = within(await screen.findByRole("alertdialog"))
      await user.click(
        dialog.getByRole("button", { name: "Delete testimonial" })
      )
      await waitFor(() =>
        expect(navigation.replace).toHaveBeenCalledWith(
          "/dashboard/testimonials/mine"
        )
      )
      expect(await screen.findByText("No submissions yet")).toBeVisible()
      expect(
        await screen.findByText(
          "Volunteer stories will appear here once published."
        )
      ).toBeVisible()
      expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument()
      expect(requests).toBe(1)
    }
  )

  it("keeps delete confirmation open on failure and allows a successful retry", async () => {
    identity("testimonials.read_own", "testimonials.delete_own")
    let fail = true
    server.use(
      http.get(`${origin}/api/v1/testimonials/story-1`, () =>
        HttpResponse.json({ data: record })
      ),
      http.delete(`${origin}/api/v1/testimonials/story-1`, () =>
        fail
          ? HttpResponse.json(
              { detail: "Deletion temporarily unavailable" },
              { status: 503 }
            )
          : new HttpResponse(null, { status: 204 })
      )
    )
    const view = renderWithProviders(
      <TestimonialDetailPage id="story-1" view="own" />
    )
    navigation.replace.mockImplementation(() => view.unmount())
    const user = userEvent.setup()
    await user.click(
      await screen.findByRole("button", { name: "Other actions" })
    )
    await user.click(
      await screen.findByRole("menuitem", { name: "Delete testimonial" })
    )
    const dialog = within(await screen.findByRole("alertdialog"))
    await user.click(dialog.getByRole("button", { name: "Delete testimonial" }))
    expect(await dialog.findByRole("alert")).toHaveTextContent(
      "Deletion temporarily unavailable"
    )
    expect(navigation.replace).not.toHaveBeenCalled()
    fail = false
    await user.click(dialog.getByRole("button", { name: "Delete testimonial" }))
    await waitFor(() =>
      expect(navigation.replace).toHaveBeenCalledWith(
        "/dashboard/testimonials/mine"
      )
    )
  })

  it("hides owner deletion without permission and keeps deleted admin records read-only", async () => {
    identity("testimonials.read_own", "testimonials.withdraw_own")
    server.use(
      http.get(`${origin}/api/v1/testimonials/story-1`, () =>
        HttpResponse.json({ data: record })
      )
    )
    const own = renderWithProviders(
      <TestimonialDetailPage id="story-1" view="own" />
    )
    await screen.findByText("Pending", { exact: true })
    expect(
      screen.queryByRole("button", { name: "Other actions" })
    ).not.toBeInTheDocument()
    own.unmount()
    identity(
      "testimonials.read_all",
      "testimonials.publish",
      "testimonials.reject",
      "testimonials.unpublish",
      "testimonials.delete_own"
    )
    server.use(
      http.get(`${origin}/api/v1/admin/testimonials/story-1`, () =>
        HttpResponse.json({
          data: {
            ...record,
            status: "PUBLISHED",
            deleted_at: "2026-11-06T06:00:00Z",
          },
        })
      )
    )
    renderWithProviders(<TestimonialDetailPage id="story-1" />)
    expect(await screen.findByText("Deleted", { exact: true })).toBeVisible()
    expect(
      screen.getByText(/The author deleted this testimonial/)
    ).toBeVisible()
    for (const name of [
      "Other actions",
      "Publish",
      "View landing page",
      "Withdraw testimonial",
    ])
      expect(screen.queryByRole("button", { name })).not.toBeInTheDocument()
  })

  it("shows every published story once in reduced-motion mode", async () => {
    const stories = [
      {
        id: "story-a",
        quote: "Our first volunteer story",
        name: "First Author",
        role: "Volunteer",
      },
      {
        id: "story-b",
        quote: "Our second volunteer story",
        name: "Second Author",
        role: "Cluster Coordinator",
      },
      {
        id: "story-c",
        quote: "Our third volunteer story",
        name: "Third Author",
        role: "Volunteer",
      },
    ]
    server.use(
      http.get(`${origin}/api/v1/public/testimonials`, () =>
        HttpResponse.json(page(stories))
      )
    )
    renderWithProviders(<ScrollingTestimonialsSection />)
    const region = await screen.findByRole("region", {
      name: "Y-VIA testimonials",
    })
    expect(within(region).getAllByRole("listitem")).toHaveLength(stories.length)
    for (const story of stories) {
      expect(within(region).getByText(story.quote)).toBeVisible()
      expect(within(region).getByText(story.name)).toBeVisible()
    }
    expect(
      screen.queryByRole("button", { name: "Pause testimonials" })
    ).not.toBeInTheDocument()
  })
})
