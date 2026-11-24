import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { expect, it, vi } from "vitest"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { CoordinatorsPage } from "@/features/coordinators/pages/coordinators-page"
import { server } from "@/tests/mocks/server"
import { renderWithProviders } from "@/tests/render"

const { push } = vi.hoisted(() => ({ push: vi.fn() }))

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push }),
  usePathname: () => "/dashboard/coordinators",
  useParams: () => ({}),
}))

it("opens the public directory inside Coordinators and links to profile preview", async () => {
  const user = userEvent.setup()
  const origin = "https://api.vmis.test/api/v1"
  const profileRequest = vi.fn(() =>
    HttpResponse.json({
      data: [
        {
          id: "person",
          name: "Pema Dorji",
          avatar_file_id: "account-avatar",
          assignments: [],
          visibility: "PUBLISHED",
          review_status: "APPROVED",
        },
      ],
      meta: { total_items: 1 },
    })
  )
  setAccessToken("synthetic-staff-access")
  const avatarRequest = vi.fn(() =>
    HttpResponse.json({
      data: {
        file_id: "account-avatar",
        download_url: "https://storage.example.test/account-avatar.png",
        expires_at: new Date(Date.now() + 120_000).toISOString(),
      },
    })
  )
  server.use(
    http.get(`${origin}/auth/me`, () =>
      HttpResponse.json({
        data: {
          id: "reviewer",
          permissions: ["coordinators.assignments.read"],
        },
      })
    ),
    http.get(`${origin}/admin/coordinators`, () =>
      HttpResponse.json({ data: [], meta: { total_items: 0 } })
    ),
    http.get(`${origin}/admin/public-coordinators`, profileRequest),
    http.get(`${origin}/admin/coordinators/person/avatar-url`, avatarRequest)
  )
  const { rerender } = renderWithProviders(<CoordinatorsPage />)
  const directoryTab = await screen.findByRole("tab", {
    name: "Public directory",
  })
  expect(screen.getByRole("tab", { name: "Assignments" })).toHaveAttribute(
    "aria-selected",
    "true"
  )
  expect(profileRequest).not.toHaveBeenCalled()
  await user.click(directoryTab)
  expect(push).toHaveBeenCalledWith("/dashboard/coordinators/public-profiles", {
    scroll: false,
  })

  rerender(<CoordinatorsPage showPublicDirectory />)
  expect(screen.getByRole("tab", { name: "Public directory" })).toHaveAttribute(
    "aria-selected",
    "true"
  )
  const table = await screen.findByRole("table")
  await waitFor(() => expect(avatarRequest).toHaveBeenCalledTimes(1))
  await user.click(
    within(table).getByRole("button", { name: "Preview Pema Dorji" })
  )
  expect(push).toHaveBeenLastCalledWith(
    "/dashboard/coordinators/public-profiles/person?preview=1"
  )
})
