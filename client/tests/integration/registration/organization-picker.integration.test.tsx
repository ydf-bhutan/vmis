import { useState } from "react"
import { screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { describe, expect, it, vi } from "vitest"
import { OrganizationPicker } from "@/features/registration/components/organization-picker"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"

describe("organization selection", () => {
  it("starts within the selected district, retains selection across searches and offers the wider country", async () => {
    const queries: URLSearchParams[] = []
    server.use(
      http.get("https://api.vmis.test/api/v1/organizations", ({ request }) => {
        const query = new URL(request.url).searchParams
        queries.push(query)
        return HttpResponse.json({
          data: query.get("search")
            ? []
            : [{ id: "organization-1", name: "Approved School" }],
          meta: { page: 1, has_next: false },
        })
      })
    )
    const requested = vi.fn()
    function Picker() {
      const [selected, setSelected] = useState({ id: "", name: "" })
      return (
        <OrganizationPicker
          countryId="country-1"
          locationId="district-1"
          selected={selected.id}
          selectedName={selected.name}
          onSelect={setSelected}
          onRequest={requested}
        />
      )
    }
    const user = userEvent.setup()
    const { queryClient } = renderWithProviders(<Picker />)
    await user.click(
      await screen.findByRole("radio", { name: "Approved School" })
    )
    expect(screen.getByText(/Selected organization/)).toHaveTextContent(
      "Approved School"
    )
    expect(queries[0].get("location_id")).toBe("district-1")
    expect(queries[0].get("include_descendants")).toBe("true")
    await user.type(screen.getByRole("textbox"), "missing")
    await screen.findByText(/No matching approved organization/)
    expect(screen.getByText(/Selected organization/)).toHaveTextContent(
      "Approved School"
    )
    expect(
      screen.queryByRole("button", { name: "Previous results" })
    ).not.toBeInTheDocument()
    await user.click(
      screen.getByRole("button", { name: "Search across the country" })
    )
    await user.click(
      screen.getByRole("button", { name: "Request to add an organization" })
    )
    expect(requested).toHaveBeenCalledOnce()
    queryClient.clear()
  })
})
