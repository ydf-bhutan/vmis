import { useState } from "react"
import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"
import { EventFormRequirementsStep } from "./event-form-requirements-step"
import type { EventFormStepContext } from "./event-form-step-context"

let deadline = ""

function Fixture() {
  const [values, setValues] = useState({
    capacity: "25",
    timezoneName: "Asia/Thimphu",
    startAt: "2026-12-20T09:00",
    registrationClosesAt: "",
    ageEnabled: false,
    minAge: "",
    maxAge: "",
    gender: "ANY",
    allowance: false,
    allowanceAmount: "",
    allowancePaymentBasis: "",
    skillIds: [],
  })
  const context = {
    values,
    fieldErrors: {},
    update: (key: string, value: unknown) => {
      if (key === "registrationClosesAt") deadline = String(value)
      setValues((current) => ({ ...current, [key]: value }))
    },
    options: {
      isPending: false,
      isError: false,
      refetch: vi.fn(),
      data: { skills: [], failedCatalogs: [] },
    },
    localDatePart: (value: string) => value.slice(0, 10),
    localTimePart: (value: string, fallback: string) =>
      value.slice(11, 16) || fallback,
    localDateString: (date: Date) =>
      [
        date.getFullYear(),
        String(date.getMonth() + 1).padStart(2, "0"),
        String(date.getDate()).padStart(2, "0"),
      ].join("-"),
  } as unknown as EventFormStepContext
  return <EventFormRequirementsStep context={context} />
}

function day(label: string) {
  return screen.getByRole("gridcell", { name: label })
}

describe("registration deadline", () => {
  beforeEach(() => {
    deadline = ""
    // 2 pm on 17 December 2026 in Thimphu (UTC+6).
    vi.useFakeTimers({ toFake: ["Date"] })
    vi.setSystemTime(new Date("2026-12-17T08:00:00Z"))
  })
  afterEach(() => vi.useRealTimers())

  it("only offers days from today until the event starts", async () => {
    const user = userEvent.setup()
    render(<Fixture />)
    expect(
      screen.getByText(
        /^Choose a time from now until the event starts \(20 Dec 2026, 9:00\sam\)\.$/
      )
    ).toBeVisible()
    await user.click(screen.getByRole("button", { name: "Open date calendar" }))

    expect(day("Wednesday, December 16, 2026")).toBeDisabled()
    expect(day("Thursday, December 17, 2026")).toBeEnabled()
    expect(day("Sunday, December 20, 2026")).toBeEnabled()
    expect(day("Monday, December 21, 2026")).toBeDisabled()

    await user.click(day("Thursday, December 17, 2026"))
    expect(deadline).toBe("2026-12-17T17:00")
    expect(screen.getByLabelText("Registration deadline time")).toHaveAttribute(
      "min",
      "14:00"
    )
  })

  it("closes no later than the start time on the event day", async () => {
    const user = userEvent.setup()
    render(<Fixture />)
    await user.click(screen.getByRole("button", { name: "Open date calendar" }))
    await user.click(day("Sunday, December 20, 2026"))
    expect(deadline).toBe("2026-12-20T09:00")
    const time = screen.getByLabelText("Registration deadline time")
    expect(time).toHaveAttribute("max", "09:00")
    expect(time).not.toHaveAttribute("min")
  })
})
