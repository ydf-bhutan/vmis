import { screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { beforeEach, describe, expect, it, vi } from "vitest"

import { setAccessToken } from "@/features/auth/lib/access-token"
import { TestimonialAddPage } from "@/features/testimonials/pages/testimonial-add-page"
import { TestimonialsPage } from "@/features/testimonials/pages/testimonials-page"
import type { Testimonial } from "@/features/testimonials/types/testimonial"
import { server } from "@/tests/mocks/server"
import { renderWithProviders } from "@/tests/render"

const origin = "https://api.vmis.test"
const navigation = vi.hoisted(() => ({ push: vi.fn(), replace: vi.fn() }))
vi.mock("next/navigation", () => ({ useRouter: () => navigation }))

const added: Testimonial = {
  id: "story-9",
  source: "ADDED",
  submitter_user_id: null,
  submitter_name: "Karma Wangmo",
  submitter_email: null,
  user_type: "Community partner, Paro",
  title: "River clean-up",
  status: "PUBLISHED",
  created_at: "2026-12-17T06:00:00Z",
  updated_at: "2026-12-17T06:00:00Z",
  published_at: "2026-12-17T06:00:00Z",
  experience_description: "The river looked new again.",
  lessons_learned: null,
  added_by_name: "Staff Member",
  consent_confirmed_at: "2026-12-17T06:00:00Z",
  status_changed_by_user_id: null,
  status_changed_by_name: null,
  status_changed_at: null,
  status_events: [],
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
  navigation.push.mockReset()
})

describe("adding a testimonial on someone's behalf", () => {
  it("requires consent, previews the story and publishes it", async () => {
    identity(
      "testimonials.read_all",
      "testimonials.create",
      "testimonials.publish"
    )
    const bodies: unknown[] = []
    server.use(
      http.post(`${origin}/api/v1/admin/testimonials`, async ({ request }) => {
        bodies.push(await request.json())
        return HttpResponse.json({ data: added }, { status: 201 })
      })
    )
    const user = userEvent.setup()
    renderWithProviders(<TestimonialAddPage />)

    const publish = await screen.findByRole("button", {
      name: "Publish testimonial",
    })
    await user.click(publish)
    expect(await screen.findByText("Enter the author's name.")).toBeVisible()
    expect(
      screen.getByText("Confirm the author agreed before adding their story.")
    ).toBeVisible()
    expect(bodies).toEqual([])

    await user.type(screen.getByRole("textbox", { name: "Name" }), "Karma")
    await user.type(
      screen.getByRole("textbox", { name: "Role or affiliation" }),
      "Community partner, Paro"
    )
    await user.type(
      screen.getByRole("textbox", { name: "Title" }),
      "River clean-up"
    )
    await user.type(
      screen.getByRole("textbox", { name: "Testimonial" }),
      "The river looked new again."
    )
    const preview = screen.getByRole("figure", {
      name: "Landing page preview",
    })
    expect(preview).toHaveTextContent("The river looked new again.")
    expect(preview).toHaveTextContent("Community partner, Paro")

    await user.click(
      screen.getByRole("checkbox", {
        name: /The author agreed to share this publicly/,
      })
    )
    await user.click(publish)
    await waitFor(() => expect(bodies).toHaveLength(1))
    expect(bodies[0]).toEqual({
      author_name: "Karma",
      author_role: "Community partner, Paro",
      title: "River clean-up",
      quote: "The river looked new again.",
      consent_confirmed: true,
      publish: true,
    })
    await waitFor(() =>
      expect(navigation.push).toHaveBeenCalledWith(
        "/dashboard/testimonials/story-9"
      )
    )
  })

  it("only offers review when the user cannot publish", async () => {
    identity("testimonials.read_all", "testimonials.create")
    renderWithProviders(<TestimonialAddPage />)
    expect(
      await screen.findByRole("button", { name: "Add for review" })
    ).toBeVisible()
    expect(
      screen.queryByRole("button", { name: "Publish testimonial" })
    ).not.toBeInTheDocument()
  })

  it("shows Add testimonial on the review list only with the permission", async () => {
    server.use(
      http.get(`${origin}/api/v1/admin/testimonials`, () =>
        HttpResponse.json({
          data: [added],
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
    identity("testimonials.read_all", "testimonials.create")
    const { unmount } = renderWithProviders(<TestimonialsPage />)
    expect(await screen.findByText("Added by staff")).toBeVisible()
    expect(
      screen.getByRole("button", { name: "Add testimonial" })
    ).toHaveAttribute("href", "/dashboard/testimonials/new")
    unmount()

    identity("testimonials.read_all")
    renderWithProviders(<TestimonialsPage />)
    await screen.findByText("Added by staff")
    expect(
      screen.queryByRole("button", { name: "Add testimonial" })
    ).not.toBeInTheDocument()
  })
})
