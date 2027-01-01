import { render } from "@testing-library/react"
import { afterEach, beforeEach, expect, test, vi } from "vitest"

import { Table, TableBody, TableCell, TableRow } from "@/components/ui/table"

let content = 900

beforeEach(() => {
  content = 900
  vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockReturnValue(700)
  vi.spyOn(HTMLElement.prototype, "scrollWidth", "get").mockImplementation(
    () => content
  )
})
afterEach(() => vi.restoreAllMocks())

const view = (beside: boolean) => (
  <div data-beside-vimo={beside || undefined}>
    <Table responsive>
      <TableBody>
        <TableRow>
          <TableCell>Row</TableCell>
        </TableRow>
      </TableBody>
    </Table>
  </div>
)
const tight = (root: HTMLElement) =>
  root
    .querySelector('[data-slot="table-container"]')
    ?.hasAttribute("data-tight")

test("a table whose columns do not fit becomes cards only beside Vimo", () => {
  const { container, rerender } = render(view(true))
  expect(tight(container)).toBe(true)

  rerender(view(false))
  expect(tight(container)).toBe(false)
})

test("a table that fits stays a table", () => {
  content = 700
  const { container } = render(view(true))
  expect(tight(container)).toBe(false)
})
