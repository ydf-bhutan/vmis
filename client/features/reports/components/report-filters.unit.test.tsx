import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { useState } from "react"
import { expect, it } from "vitest"
import type { ReportFilters, ReportsOverview } from "../types"
import { ReportFiltersBar, defaultReportFilters } from "./report-filters"

const options = {
  dzongkhags: [{ id: "paro", label: "Paro" }],
  organizations: [{ id: "school", label: "Community School" }],
  organization_types: [],
  event_types: [{ id: "cleanup", label: "Clean-up" }],
} as unknown as ReportsOverview["options"]

function Harness() {
  const [filters, setFilters] = useState<ReportFilters>(defaultReportFilters)
  return (
    <ReportFiltersBar
      filters={filters}
      options={options}
      onChange={setFilters}
      scopeOnly
      showEventType
      showVolunteerStatus={false}
      actions={<button type="button">Analyze with Vimo</button>}
    />
  )
}

it("puts the period first, filters as compact choices and clears them", async () => {
  const user = userEvent.setup()
  render(<Harness />)

  expect(
    screen.getByRole("combobox", { name: "Reporting period" })
  ).toBeVisible()
  expect(screen.getByLabelText("Month")).toHaveValue(
    defaultReportFilters().date_from.slice(0, 7)
  )
  expect(
    screen.getByRole("button", { name: "Analyze with Vimo" })
  ).toBeVisible()
  // Nothing to clear until a filter is chosen.
  expect(screen.queryByRole("button", { name: "Clear filters" })).toBeNull()

  await user.click(screen.getByRole("button", { name: "Dzongkhag" }))
  await user.click(await screen.findByRole("menuitemradio", { name: "Paro" }))
  expect(
    screen.getByRole("button", { name: "Dzongkhag: Paro" })
  ).toHaveTextContent("Paro")

  await user.click(screen.getByRole("button", { name: "Clear filters" }))
  expect(screen.getByRole("button", { name: "Dzongkhag" })).toBeVisible()
  expect(screen.queryByRole("button", { name: "Clear filters" })).toBeNull()
})
