import { screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { expect, it, vi } from "vitest"
import { CoordinatorsDirectory } from "@/features/coordinators/components/coordinators-directory"
import { server } from "@/tests/mocks/server"
import { renderWithProviders } from "@/tests/render"

const endpoint = "https://api.vmis.test/api/v1/public/coordinators"

it("shows a limited preview from the public API on the homepage", async () => {
  const list = vi.fn(({ request }: { request: Request }) => {
    expect(new URL(request.url).searchParams.get("page_size")).toBe("3")
    return HttpResponse.json({
      data: [
        {
          id: "public-profile",
          name: "Pema Dorji",
          assignments: [
            {
              kind: "ORGANIZATION",
              role: "Cluster Coordinator",
              organization: "Community School",
              dzongkhag: "Thimphu",
            },
          ],
          introduction: "I support youth volunteering.",
          quote: null,
          portrait_url: "/api/v1/public/coordinators/public-profile/portrait",
        },
      ],
      meta: { total_pages: 1 },
    })
  })
  server.use(
    http.get(endpoint, list),
    http.get(`${endpoint}/public-profile/portrait`, () =>
      HttpResponse.json({
        data: { download_url: "https://storage.example.test/portrait.png" },
      })
    )
  )

  renderWithProviders(<CoordinatorsDirectory featured />)
  expect(screen.getByText(/Loading coordinators/)).toBeInTheDocument()
  expect(
    await screen.findByRole("heading", { name: "Pema Dorji" })
  ).toBeVisible()
  expect(screen.getByText("Community School · Thimphu")).toBeVisible()
  expect(
    await screen.findByRole("img", { name: "Portrait of Pema Dorji" })
  ).toBeVisible()
  expect(
    screen.getByRole("link", { name: "View coordinator directory" })
  ).toHaveAttribute("href", "/coordinators#directory")
})

it("offers retry after a public API error and shows the empty response", async () => {
  const list = vi
    .fn()
    .mockReturnValueOnce(HttpResponse.json({}, { status: 503 }))
    .mockReturnValueOnce(
      HttpResponse.json({ data: [], meta: { total_pages: 0 } })
    )
  server.use(http.get(endpoint, list))
  renderWithProviders(<CoordinatorsDirectory featured />)

  await userEvent.click(
    await screen.findByRole("button", { name: "Try again" })
  )
  expect(await screen.findByText("No coordinators yet")).toBeVisible()
  expect(list).toHaveBeenCalledTimes(2)
})
