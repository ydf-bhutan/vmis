import { useState } from "react"
import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { expect, it } from "vitest"
import { Checkbox } from "./checkbox"
import { SortableTableHead } from "./table-sort"
import { nextSortDirection, type SortDirection } from "@/lib/table-sort"

it("sorts by mouse and keyboard without toggling the neighboring select-all checkbox", async () => {
  function Table() {
    const [direction, setDirection] = useState<SortDirection>("asc")
    const [selected, setSelected] = useState(false)
    return (
      <table>
        <thead>
          <tr>
            <SortableTableHead
              label="Name"
              direction={direction}
              onSort={() => setDirection(nextSortDirection(direction))}
              selection={
                <Checkbox
                  aria-label="Select this page"
                  checked={selected}
                  onCheckedChange={(value) => setSelected(value === true)}
                />
              }
            />
          </tr>
        </thead>
      </table>
    )
  }
  const user = userEvent.setup()
  render(<Table />)
  const checkbox = screen.getByRole("checkbox", { name: "Select this page" })
  await user.click(
    screen.getByRole("button", { name: "Sort by Name descending" })
  )
  expect(screen.getByRole("columnheader")).toHaveAttribute(
    "aria-sort",
    "descending"
  )
  expect(checkbox).not.toBeChecked()
  await user.keyboard("{Enter}")
  expect(screen.getByRole("columnheader")).toHaveAttribute(
    "aria-sort",
    "ascending"
  )
  await user.click(checkbox)
  expect(checkbox).toBeChecked()
  expect(screen.getByRole("columnheader")).toHaveAttribute(
    "aria-sort",
    "ascending"
  )
})
