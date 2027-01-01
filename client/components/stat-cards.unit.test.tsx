import { useState } from "react"
import { render, screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { expect, it } from "vitest"

import { StatCards } from "@/components/stat-cards"

function Filter({ value = 1200 }: { value?: number }) {
  const [pressed, setPressed] = useState(false)
  return (
    <StatCards
      label="Requests"
      cards={[
        {
          label: "Awaiting review",
          value,
          pressed,
          onPress: () => setPressed(!pressed),
        },
        { label: "Attendance to review", value: 0 },
      ]}
    />
  )
}

it("filters with a button and clears the filter when pressed again", async () => {
  const user = userEvent.setup()
  render(<Filter />)
  const group = within(screen.getByRole("group", { name: "Requests" }))
  const card = group.getByRole("button")
  expect(card).toHaveAccessibleName(/Awaiting review\s*1,200/)
  expect(card).toHaveAttribute("aria-pressed", "false")
  await user.tab()
  expect(card).toHaveFocus()
  await user.keyboard("{Enter}")
  expect(card).toHaveAttribute("aria-pressed", "true")
  await user.click(card)
  expect(card).toHaveAttribute("aria-pressed", "false")
  // A number without a matching filter is plain text.
  expect(group.getByText("Attendance to review")).toBeInTheDocument()
})

it("shows plain numbers as a description list", () => {
  render(
    <StatCards
      label="Totals"
      cards={[{ label: "Submissions", value: 0, note: "This month" }]}
    />
  )
  const totals = within(screen.getByRole("region", { name: "Totals" }))
  expect(totals.getByRole("term")).toHaveTextContent("Submissions")
  expect(totals.getAllByRole("definition").map((d) => d.textContent)).toEqual([
    "0",
    "This month",
  ])
  expect(totals.queryByRole("button")).toBeNull()
})

it("keeps its place while loading and shows a dash when the count failed", () => {
  const cards = [{ label: "Open", onPress: () => {} }]
  const { rerender } = render(
    <StatCards label="Events" cards={cards} pending />
  )
  expect(screen.getByRole("group")).toHaveAttribute("aria-busy", "true")
  expect(screen.queryByText("—")).toBeNull()
  rerender(<StatCards label="Events" cards={cards} />)
  expect(screen.getByRole("button")).toHaveTextContent("Open—")
})

it("leaves filter cards out when there is nothing to count", () => {
  const { container } = render(<Filter value={0} />)
  expect(container).toBeEmptyDOMElement()
})

it("keeps a pressed card so the filter can be cleared", () => {
  render(
    <StatCards
      label="Events"
      cards={[{ label: "Open", value: 0, pressed: true, onPress: () => {} }]}
    />
  )
  expect(screen.getByRole("button")).toHaveAttribute("aria-pressed", "true")
})
