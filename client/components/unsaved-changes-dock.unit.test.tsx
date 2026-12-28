import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"
import { UnsavedChangesDock } from "./unsaved-changes-dock"

function dock(open: boolean, onDiscard = vi.fn(), onSubmit = vi.fn()) {
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault()
        onSubmit()
      }}
    >
      <UnsavedChangesDock
        open={open}
        submitLabel="Save Changes"
        onDiscard={onDiscard}
      />
    </form>
  )
}

describe("UnsavedChangesDock", () => {
  it("is out of reach until something changes", () => {
    const { rerender } = render(dock(false))
    const group = document.querySelector('[role="group"]')
    expect(group).toHaveAttribute("inert")
    rerender(dock(true))
    expect(group).not.toHaveAttribute("inert")
    expect(screen.getByText("Unsaved changes")).toBeInTheDocument()
  })

  it("discards without submitting, and submits the form", async () => {
    const discard = vi.fn()
    const submit = vi.fn()
    render(dock(true, discard, submit))
    await userEvent.click(screen.getByRole("button", { name: "Discard" }))
    expect(discard).toHaveBeenCalledOnce()
    expect(submit).not.toHaveBeenCalled()
    await userEvent.click(screen.getByRole("button", { name: "Save Changes" }))
    expect(submit).toHaveBeenCalledOnce()
  })
})
