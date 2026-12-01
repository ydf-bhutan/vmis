import { useState } from "react"
import { render, screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"
import { EventFormImpactStep } from "./event-form-impact-step"
import type { EventFormStepContext } from "./event-form-step-context"

function Fixture() {
  const [values, setValues] = useState({
    focusAreaIds: ["unavailable"],
    sdgIds: [],
    gnhPillarIds: [],
  })
  const [search, setSearch] = useState({ focus: "", sdg: "", gnh: "" })
  const context = {
    values,
    search,
    setSearch,
    fieldErrors: {},
    update: (key: string, value: string[]) =>
      setValues((current) => ({ ...current, [key]: value })),
    options: {
      isPending: false,
      isError: false,
      refetch: vi.fn(),
      data: {
        focusAreas: [
          { id: "one", name: "Education" },
          { id: "two", name: "Environment" },
        ],
        sdgs: [{ id: "sdg", name: "Quality education" }],
        gnhPillars: [{ id: "gnh", name: "Good governance" }],
        failedCatalogs: [],
      },
    },
  } as unknown as EventFormStepContext
  return <EventFormImpactStep context={context} />
}

describe("event impact selectors", () => {
  it("allows selecting and removing choices while preserving unavailable saved selections", async () => {
    const user = userEvent.setup()
    render(<Fixture />)
    await user.click(screen.getByRole("combobox", { name: "Focus areas" }))
    await user.click(await screen.findByRole("option", { name: "Education" }))
    await user.keyboard("{Escape}")
    const selected = screen.getByLabelText("Selected focus areas")
    expect(
      within(selected).getByRole("button", { name: "Remove Education" })
    ).toBeInTheDocument()
    expect(
      within(selected).getByRole("button", {
        name: "Remove unavailable selection",
      })
    ).toBeInTheDocument()
    await user.click(
      within(selected).getByRole("button", { name: "Remove Education" })
    )
    expect(
      screen.queryByRole("button", { name: "Remove Education" })
    ).not.toBeInTheDocument()
    expect(
      screen.getByRole("button", { name: "Remove unavailable selection" })
    ).toBeInTheDocument()
  })
})
