import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { UnsavedChangesGuard } from "./unsaved-changes-guard"

const push = vi.hoisted(() => vi.fn())
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }))

const followed = vi.fn((event: React.MouseEvent) => event.preventDefault())

function page(when: boolean) {
  return (
    <>
      <a href="/dashboard/roles" onClick={followed}>
        Back
      </a>
      <UnsavedChangesGuard when={when} />
    </>
  )
}

describe("UnsavedChangesGuard", () => {
  beforeEach(() => {
    push.mockClear()
    followed.mockClear()
  })

  it("lets links through when nothing changed", async () => {
    render(page(false))
    await userEvent.click(screen.getByRole("link", { name: "Back" }))
    expect(followed).toHaveBeenCalledOnce()
    expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument()
  })

  it("holds the link until the user decides", async () => {
    render(page(true))
    await userEvent.click(screen.getByRole("link", { name: "Back" }))
    expect(followed).not.toHaveBeenCalled()
    await userEvent.click(screen.getByRole("button", { name: "Keep editing" }))
    expect(push).not.toHaveBeenCalled()

    await userEvent.click(screen.getByRole("link", { name: "Back" }))
    await userEvent.click(
      screen.getByRole("button", { name: "Leave without saving" })
    )
    expect(push).toHaveBeenCalledWith("/dashboard/roles")
  })

  it("warns before the tab closes only while there are changes", () => {
    const { rerender } = render(page(true))
    const closing = () => {
      const event = new Event("beforeunload", { cancelable: true })
      window.dispatchEvent(event)
      return event.defaultPrevented
    }
    expect(closing()).toBe(true)
    rerender(page(false))
    expect(closing()).toBe(false)
  })
})
