import { useState } from "react"
import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { initialDraft } from "../data/registration-options"
import { changeLocation } from "../lib/location-draft"
import { RegistrationLocationFields } from "./registration-location-fields"

const catalog: Record<string, { id: string; name: string }[]> = {}

vi.mock("@tanstack/react-query", () => ({
  useQuery: ({
    queryKey,
    enabled,
  }: {
    queryKey: string[]
    enabled: boolean
  }) => ({
    data: enabled ? (catalog[queryKey.at(-1)!] ?? []) : undefined,
    isPending: !enabled,
    isFetching: false,
    isSuccess: enabled,
    isError: false,
  }),
}))

const countries = [
  {
    id: "bt",
    name: "Bhutan",
    is_bhutan: true,
    structured_locations_enabled: true,
  },
]

function Form({
  gewog = "",
  chiwog = "",
}: {
  gewog?: string
  chiwog?: string
}) {
  const [draft, setDraft] = useState({
    ...initialDraft,
    country: "bt",
    dzongkhag: "dz",
    gewog,
    chiwog,
  })
  return (
    <RegistrationLocationFields
      draft={draft}
      countries={countries}
      districts={[{ id: "dz", name: "Thimphu" }]}
      onChange={(name, value) =>
        setDraft((current) => changeLocation(current, name, value, countries))
      }
      errors={{}}
    />
  )
}

describe("registration location fields", () => {
  beforeEach(() => {
    for (const key of Object.keys(catalog)) delete catalog[key]
    catalog.GEWOG = [{ id: "gewog", name: "Genekha" }]
    catalog.CHIWOG = [{ id: "chiwog", name: "Wangbama" }]
  })

  it("clears a Gewog and its Chiwog from the dropdown", async () => {
    const user = userEvent.setup()
    render(<Form gewog="gewog" chiwog="chiwog" />)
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

  it("offers Thromdes beside Gewogs and switches to Demkhongs", async () => {
    catalog.THROMDE = [{ id: "thromde", name: "Thimphu Thromde" }]
    catalog.DEMKHONG = [{ id: "demkhong", name: "Motithang" }]
    const user = userEvent.setup()
    render(<Form />)
    const jurisdiction = screen.getByRole("combobox", {
      name: /Gewog or Thromde/,
    })
    expect(
      screen.getByText(/Choose the Thromde if you live within the city/)
    ).toBeVisible()
    await user.click(jurisdiction)
    expect(await screen.findByRole("option", { name: "Genekha" })).toBeVisible()
    await user.click(
      await screen.findByRole("option", { name: "Thimphu Thromde" })
    )
    const subdivision = screen.getByRole("combobox", { name: /Demkhong/ })
    expect(subdivision).toBeEnabled()
    await user.click(subdivision)
    expect(
      await screen.findByRole("option", { name: "Motithang" })
    ).toBeVisible()
    expect(
      screen.queryByRole("option", { name: "Wangbama" })
    ).not.toBeInTheDocument()
  })
})
