import { useState } from "react"
import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"
import { LocationSearchSelect } from "./location-search-select"
import type { LocationSummary } from "@/features/locations/types"

vi.mock("@tanstack/react-query", () => ({ useQueries: () => [] }))
vi.mock("@/features/locations/hooks/use-public-locations", () => ({
  useLocationSearch: () => ({ data: [], isPending: false, isError: false }),
  useLocationPath: () => ({ data: null, isPending: false, isError: false }),
}))
vi.mock("@/features/locations/hooks/use-admin-locations", () => ({
  useAdminLocations: () => ({
    data: { data: [], meta: { total_pages: 1 } },
    isPending: false,
    isError: false,
  }),
}))

describe("LocationSearchSelect", () => {
  it("allows clearing an existing value without a search term", async () => {
    const changed = vi.fn()
    const location = {
      id: "area",
      name: "Thimphu",
      country_id: "bt",
      location_type_id: "district",
      parent_id: null,
      is_active: true,
    } as LocationSummary
    function Form() {
      const [value, setValue] = useState<LocationSummary | null>(location)
      return (
        <LocationSearchSelect
          countryId="bt"
          value={value}
          onValueChange={(next) => {
            setValue(next)
            changed(next)
          }}
        />
      )
    }
    const user = userEvent.setup()
    render(<Form />)
    await user.click(screen.getByRole("combobox", { name: "Select location" }))
    await user.click(
      await screen.findByRole("option", { name: "Clear selection" })
    )
    expect(changed).toHaveBeenCalledWith(null)
  })
})
