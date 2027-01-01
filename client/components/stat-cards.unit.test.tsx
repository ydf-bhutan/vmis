import { render, screen, within } from "@testing-library/react"
import { expect, it } from "vitest"

import { StatCards } from "@/components/stat-cards"

it("shows the numbers as text, without anything to press", () => {
  render(
    <StatCards
      label="Totals"
      cards={[
        { label: "Submissions", value: 1200, note: "This month" },
        { label: "Respondents", value: 0 },
      ]}
    />
  )
  const totals = within(screen.getByRole("region", { name: "Totals" }))
  expect(totals.getAllByRole("term").map((t) => t.textContent)).toEqual([
    "Submissions",
    "Respondents",
  ])
  expect(totals.getAllByRole("definition").map((d) => d.textContent)).toEqual([
    "1,200",
    "This month",
    "0",
  ])
  expect(totals.queryByRole("button")).toBeNull()
})

it("keeps its place while loading and shows a dash when the count failed", () => {
  const cards = [{ label: "Open" }]
  const { rerender } = render(
    <StatCards label="Events" cards={cards} pending />
  )
  expect(screen.getByRole("region")).toHaveAttribute("aria-busy", "true")
  expect(screen.queryByText("—")).toBeNull()
  rerender(<StatCards label="Events" cards={cards} />)
  expect(screen.getByRole("definition")).toHaveTextContent("—")
})

it("stays when every number is zero", () => {
  render(<StatCards label="Events" cards={[{ label: "Open", value: 0 }]} />)
  expect(screen.getByRole("region")).toHaveTextContent("Open0")
})
