import { useState } from "react"
import { screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { delay } from "msw"
import { beforeEach, describe, expect, it } from "vitest"
import { OrganizationPicker } from "@/features/registration/components/organization-picker"
import type { Organization } from "@/features/registration/types/api"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"
import {
  clearAccessToken,
  setAccessToken,
} from "@/features/auth/lib/access-token"

const organizations: Organization[] = Array.from(
  { length: 45 },
  (_, index) => ({
    id: `10000000-0000-4000-8000-${String(index + 1).padStart(12, "0")}`,
    name: `Youth Organization ${String(index + 1).padStart(2, "0")}`,
    country_id: null,
    location_id: null,
    organization_type_id: "school",
    status: "ACTIVE",
  })
)
let requests: URL[]
let failures: number
function Harness() {
  const [selected, setSelected] = useState<Organization | null>(null)
  return (
    <OrganizationPicker
      countryId=""
      locationId=""
      unfiltered
      selected={selected?.id ?? ""}
      selectedName={selected?.name}
      onSelect={setSelected}
      onRequest={() => {}}
      organizationTypes={[{ id: "school", name: "School" }]}
    />
  )
}
beforeEach(() => {
  requests = []
  failures = 0
  setAccessToken("synthetic-organization-picker-token")
  server.use(
    http.get("https://api.vmis.test/api/v1/auth/me", () =>
      HttpResponse.json({ data: { id: "picker-user" } })
    ),
    http.get(
      "https://api.vmis.test/api/v1/organizations",
      async ({ request }) => {
        const url = new URL(request.url)
        requests.push(url)
        const page = Number(url.searchParams.get("page"))
        const size = Number(url.searchParams.get("page_size"))
        const query = url.searchParams.get("search") ?? ""
        expect(size).toBe(20)
        expect(page).toBeGreaterThanOrEqual(1)
        expect(url.searchParams.has("country_id")).toBe(false)
        expect(url.searchParams.has("location_id")).toBe(false)
        if (failures-- > 0)
          return HttpResponse.json(
            { detail: "Temporary outage" },
            { status: 503 }
          )
        if (query === "slow") await delay(350)
        const matches = organizations.filter((row) =>
          row.name.toLowerCase().includes(query.toLowerCase())
        )
        return HttpResponse.json({
          data: matches.slice((page - 1) * size, page * size),
          meta: {
            page,
            page_size: size,
            total_items: matches.length,
            total_pages: Math.ceil(matches.length / size),
            has_next: page * size < matches.length,
            has_previous: page > 1,
          },
        })
      }
    )
  )
})

describe("paginated organization combobox", () => {
  it("loads an available logo through the organization-specific endpoint", async () => {
    const logoRequests: string[] = []
    organizations[0].logo_file_id = "logo-id"
    setAccessToken("synthetic-logo-token")
    server.use(
      http.get("https://api.vmis.test/api/v1/auth/me", () =>
        HttpResponse.json({ data: { id: "owner" } })
      ),
      http.get(
        "https://api.vmis.test/api/v1/organizations/:id/logo-url",
        ({ params }) => {
          logoRequests.push(String(params.id))
          return HttpResponse.json({
            data: { download_url: "https://storage.example.test/logo.png" },
          })
        }
      )
    )
    try {
      const user = userEvent.setup()
      renderWithProviders(<Harness />)
      await user.click(
        screen.getByRole("combobox", { name: "Organization / Institution" })
      )
      await screen.findByRole("option", { name: organizations[0].name })
      await waitFor(() => expect(logoRequests).toContain(organizations[0].id))
      await user.click(
        screen.getByRole("option", { name: organizations[0].name })
      )
      expect(
        screen.getByRole("combobox", { name: "Organization / Institution" })
      ).toHaveTextContent(organizations[0].name)
    } finally {
      organizations[0].logo_file_id = undefined
      clearAccessToken()
    }
  })
  it("loads on demand, pages on the server and keeps selection when reopening", async () => {
    const user = userEvent.setup()
    renderWithProviders(<Harness />)
    expect(requests).toHaveLength(0)
    await user.click(
      screen.getByRole("combobox", { name: "Organization / Institution" })
    )
    await screen.findByRole("option", { name: organizations[0].name })
    expect(screen.getAllByRole("option")).toHaveLength(20)
    expect(screen.getByText("1–20 of 45")).toBeVisible()
    expect(
      screen.getByRole("button", {
        name: "Previous organization / institution page",
      })
    ).toBeDisabled()
    await user.click(
      screen.getByRole("button", {
        name: "Next organization / institution page",
      })
    )
    await screen.findByRole("option", { name: organizations[20].name })
    expect(screen.getByText("Page 2 of 3")).toBeVisible()
    await user.click(
      screen.getByRole("option", { name: organizations[20].name })
    )
    await waitFor(() =>
      expect(screen.queryByRole("option")).not.toBeInTheDocument()
    )
    expect(
      screen.getByRole("combobox", { name: "Organization / Institution" })
    ).toHaveTextContent(organizations[20].name)
    await user.click(
      screen.getByRole("combobox", { name: "Organization / Institution" })
    )
    await screen.findByRole("option", { name: organizations[0].name })
    expect(
      screen.getByRole("combobox", { name: "Organization / Institution" })
    ).toHaveTextContent(organizations[20].name)
    await user.click(
      screen.getByRole("button", {
        name: "Next organization / institution page",
      })
    )
    await screen.findByRole("option", { name: organizations[20].name })
    await user.click(
      screen.getByRole("button", {
        name: "Next organization / institution page",
      })
    )
    await screen.findByRole("option", { name: organizations[40].name })
    expect(screen.getAllByRole("option")).toHaveLength(5)
    expect(screen.getByText("41–45 of 45")).toBeVisible()
    expect(
      screen.getByRole("button", {
        name: "Next organization / institution page",
      })
    ).toBeDisabled()
  })

  it("resets the page on search, hides stale choices, handles empty/error and retries", async () => {
    const user = userEvent.setup()
    renderWithProviders(<Harness />)
    await user.click(
      screen.getByRole("combobox", { name: "Organization / Institution" })
    )
    await screen.findByRole("option", { name: organizations[0].name })
    await user.click(
      screen.getByRole("button", {
        name: "Next organization / institution page",
      })
    )
    await screen.findByRole("option", { name: organizations[20].name })
    failures = 1
    await user.type(
      screen.getByRole("combobox", {
        name: "Search organizations / institutions",
      }),
      "  absent  "
    )
    expect(screen.queryByRole("option")).not.toBeInTheDocument()
    await screen.findByText("Organizations / Institutions could not be loaded.")
    expect(requests.at(-1)?.searchParams.get("page")).toBe("1")
    expect(requests.at(-1)?.searchParams.get("search")).toBe("absent")
    await user.click(screen.getByRole("button", { name: "Try again" }))
    expect(await screen.findByText(/No matching organizations/)).toBeVisible()
    await user.clear(
      screen.getByRole("combobox", {
        name: "Search organizations / institutions",
      })
    )
    await user.type(
      screen.getByRole("combobox", {
        name: "Search organizations / institutions",
      }),
      "03"
    )
    await screen.findByRole("option", { name: organizations[2].name })
    expect(screen.getAllByRole("option")).toHaveLength(1)
    await user.keyboard("{ArrowDown}{Enter}")
    await waitFor(() =>
      expect(
        screen.getByRole("combobox", { name: "Organization / Institution" })
      ).toHaveTextContent(organizations[2].name)
    )
  })

  it("ignores a late response for an older search", async () => {
    const user = userEvent.setup()
    renderWithProviders(<Harness />)
    await user.click(
      screen.getByRole("combobox", { name: "Organization / Institution" })
    )
    const input = await screen.findByRole("combobox", {
      name: "Search organizations / institutions",
    })
    await user.type(input, "slow")
    await waitFor(() =>
      expect(
        requests.some((url) => url.searchParams.get("search") === "slow")
      ).toBe(true)
    )
    await user.clear(input)
    await user.type(input, "04")
    await screen.findByRole("option", { name: organizations[3].name })
    await delay(400)
    expect(screen.getAllByRole("option")).toHaveLength(1)
    expect(
      screen.getByRole("option", { name: organizations[3].name })
    ).toBeVisible()
  })
})
