import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"

import { StepProgress } from "@/components/step-progress"

const steps = [
  { label: "Personal details" },
  { label: "Organization / Institution" },
  { label: "Consent" },
  { label: "Review" },
]

describe("StepProgress", () => {
  it("names the current step for narrow screens and lets people move between steps", async () => {
    const onSelect = vi.fn()
    render(
      <StepProgress
        label="Profile completion progress"
        steps={steps}
        current={1}
        onSelect={onSelect}
      />
    )
    const nav = screen.getByRole("navigation", {
      name: "Profile completion progress",
    })
    expect(nav).toHaveTextContent("Step 2 of 4: Organization / Institution")
    expect(
      screen.getByRole("button", { name: "Organization / Institution" })
    ).toHaveAttribute("aria-current", "step")
    expect(screen.getByRole("button", { name: "Consent" })).not.toHaveAttribute(
      "aria-current"
    )
    await userEvent.click(screen.getByRole("button", { name: "Review" }))
    expect(onSelect).toHaveBeenCalledWith(3)
  })

  it("can leave the current step to the page and respects disabled steps", () => {
    render(
      <StepProgress
        label="Event report steps"
        steps={steps}
        current={0}
        showCurrentStep={false}
        isStepDisabled={(index) => index > 1}
        onSelect={() => {}}
      />
    )
    expect(screen.queryByText(/Step 1 of 4/)).toBeNull()
    expect(screen.getByRole("button", { name: "Consent" })).toBeDisabled()
  })
})
