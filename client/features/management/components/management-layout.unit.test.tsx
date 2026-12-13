import { render, screen, within } from "@testing-library/react"
import { expect, it } from "vitest"

import {
  RecordsTable,
  TableCell,
  TableRow,
} from "@/features/management/components/management-layout"
import { Button } from "@/components/ui/button"

it("keeps permission-dependent columns aligned in mobile record cards", () => {
  render(
    <RecordsTable
      headers={[
        "Volunteer",
        "Volunteer hours",
        "Coordinator hours",
        "Status",
        "Actions",
      ]}
    >
      <TableRow>
        <TableCell>Sample volunteer</TableCell>
        <>
          <TableCell>12 h</TableCell>
          <TableCell>4 h</TableCell>
        </>
        <TableCell>Active</TableCell>
        <TableCell>
          <Button>View profile</Button>
        </TableCell>
      </TableRow>
    </RecordsTable>
  )

  const record = screen.getByRole("article", { name: "Record 1" })
  expect(record.querySelector("td")).toBeNull()
  expect(
    within(record).getByText("Volunteer hours").nextElementSibling
  ).toHaveTextContent("12 h")
  expect(
    within(record).getByText("Coordinator hours").nextElementSibling
  ).toHaveTextContent("4 h")
  expect(within(record).getByText("Active")).toBeVisible()
  expect(
    within(record).getByRole("button", { name: "View profile" })
  ).toBeVisible()
})
