import { useState } from "react"
import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"
import { initialDraft } from "../data/registration-options"
import { changeLocation } from "../lib/location-draft"
import { RegistrationLocationFields } from "./registration-location-fields"

vi.mock("@tanstack/react-query", () => ({
  useQuery: ({ queryKey }: { queryKey: string[] }) => ({
    data: queryKey.includes("GEWOG")
      ? [{ id: "gewog", name: "Genekha" }]
      : [{ id: "chiwog", name: "Wangbama" }],
    isPending: false,
    isFetching: false,
    isSuccess: true,
    isError: false,
  }),
}))

describe("registration location fields", () => {
  it("clears a Gewog and its Chiwog from the dropdown", async () => {
    const countries = [
      {
        id: "bt",
        name: "Bhutan",
        is_bhutan: true,
        structured_locations_enabled: true,
      },
    ]
    function Form() {
      const [draft, setDraft] = useState({
        ...initialDraft,
        country: "bt",
        dzongkhag: "dz",
        gewog: "gewog",
        chiwog: "chiwog",
      })
      return (
        <RegistrationLocationFields
          draft={draft}
          countries={countries}
          districts={[{ id: "dz", name: "Thimphu" }]}
          onChange={(name, value) =>
            setDraft((current) =>
              changeLocation(current, name, value, countries)
            )
          }
          errors={{}}
        />
      )
    }
    const user = userEvent.setup()
    render(<Form />)
    expect(
      screen.queryByRole("button", { name: /Clear.*Gewog/ })
    ).not.toBeInTheDocument()
    await user.click(screen.getByRole("combobox", { name: /Gewog/ }))
    await user.click(
      await screen.findByRole("option", { name: "Clear selection" })
    )
    expect(screen.getByRole("combobox", { name: /Chiwog/ })).toBeDisabled()
    expect(
      screen.getByRole("combobox", { name: /Gewog/ })
    ).not.toHaveTextContent("Genekha")
  })
})
