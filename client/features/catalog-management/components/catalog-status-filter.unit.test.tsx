import { useState } from "react"
import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { expect, it } from "vitest"
import {
  CatalogStatusFilter,
  type CatalogStatus,
} from "./catalog-status-filter"

it("keeps the Status label while changing the selected value", async () => {
  function Filter() {
    const [value, setValue] = useState<CatalogStatus>("all")
    return <CatalogStatusFilter value={value} onChange={setValue} />
  }
  const user = userEvent.setup()
  render(<Filter />)
  screen.getByRole("button", { name: "Status: All" }).focus()
  await user.keyboard("{ArrowDown}")
  await user.click(
    await screen.findByRole("menuitemradio", { name: "Inactive" })
  )
  expect(screen.getByRole("button", { name: "Status: Inactive" })).toBeVisible()
})

it("does not expose inactive geography options without permission", async () => {
  const user = userEvent.setup()
  render(
    <CatalogStatusFilter
      value="active"
      onChange={() => {}}
      allowInactive={false}
    />
  )
  screen.getByRole("button", { name: "Status: Active" }).focus()
  await user.keyboard("{ArrowDown}")
  await screen.findByRole("menuitemradio", { name: "Active" })
  expect(
    screen.queryByRole("menuitemradio", { name: "All statuses" })
  ).not.toBeInTheDocument()
  expect(
    screen.queryByRole("menuitemradio", { name: "Inactive" })
  ).not.toBeInTheDocument()
  expect(screen.getByRole("menuitemradio", { name: "Active" })).toBeVisible()
})
