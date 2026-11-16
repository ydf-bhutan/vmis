import { useState } from "react"
import { describe, expect, it, vi } from "vitest"
import { render, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { LocationCascadeSelect } from "./location-cascade-select"

const { locations, types } = vi.hoisted(() => ({
  locations: [
    {
      id: "dz",
      name: "Thimphu",
      country_id: "bt",
      location_type_id: "dzongkhag",
      parent_id: null,
      is_active: true,
    },
    {
      id: "gw",
      name: "Genekha",
      country_id: "bt",
      location_type_id: "gewog",
      parent_id: "dz",
      is_active: true,
    },
    {
      id: "ch",
      name: "Wangbama",
      country_id: "bt",
      location_type_id: "chiwog",
      parent_id: "gw",
      is_active: true,
    },
  ],
  types: [
    { id: "dzongkhag", name: "Dzongkhag", code: "DZONGKHAG" },
    { id: "gewog", name: "Gewog", code: "GEWOG" },
    { id: "chiwog", name: "Chiwog", code: "CHIWOG" },
  ],
}))
vi.mock("@/features/locations/hooks/use-public-locations", () => {
  const query = (rows: typeof locations) => ({
    data: { data: rows, meta: { total_pages: 1 } },
    isPending: false,
    isError: false,
    error: null,
  })
  return {
    useCountryHierarchy: () => ({
      data: {
        country: {
          id: "bt",
          name: "Bhutan",
          structured_locations_enabled: true,
        },
        types,
      },
      isPending: false,
      error: null,
    }),
    useLocationPath: () => ({
      data: { country: { id: "bt", name: "Bhutan" }, locations },
      isPending: false,
      error: null,
    }),
    useRootLocations: () =>
      query(locations.filter((row) => row.parent_id === null)),
    useLocationChildren: (_country: string, parent: string) =>
      query(locations.filter((row) => row.parent_id === parent)),
  }
})

describe("LocationCascadeSelect", () => {
  it("clears a level and its descendants from the dropdown", async () => {
    const changed = vi.fn()
    function Example() {
      const [value, setValue] = useState<string | null>("ch")
      return (
        <LocationCascadeSelect
          countryId="bt"
          value={value}
          clearMode="option"
          onValueChange={(id, path) => {
            setValue(id)
            changed(id, path)
          }}
        />
      )
    }
    const user = userEvent.setup()
    render(<Example />)
    expect(screen.getByRole("combobox", { name: "Chiwog" })).toBeVisible()
    expect(
      screen.queryByRole("button", { name: /Clear Gewog/i })
    ).not.toBeInTheDocument()
    await user.click(screen.getByRole("combobox", { name: "Gewog" }))
    await user.click(
      await screen.findByRole("option", { name: "Clear selection" })
    )
    await waitFor(() =>
      expect(changed).toHaveBeenCalledWith("dz", [locations[0]])
    )
    expect(
      screen.queryByRole("combobox", { name: "Chiwog" })
    ).not.toBeInTheDocument()
    expect(screen.getByText("Bhutan / Thimphu")).toBeVisible()
  })
})
