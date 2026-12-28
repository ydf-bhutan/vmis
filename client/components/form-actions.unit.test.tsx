import { useState } from "react"
import { act, render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { toast } from "sonner"
import { beforeEach, expect, it, vi } from "vitest"

import { FormActions } from "@/components/form-actions"
import { useFormChanges } from "@/hooks/use-form-changes"

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }))
vi.mock("sonner", () => ({
  toast: Object.assign(vi.fn(), { dismiss: vi.fn() }),
}))

const submit = vi.fn()

function Example({ editing }: { editing: boolean }) {
  const [name, setName] = useState("Saved")
  const changes = useFormChanges(name, setName)
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault()
        submit(name)
        changes.markSaved(name)
      }}
    >
      <input
        aria-label="Name"
        value={name}
        onChange={(event) => setName(event.target.value)}
      />
      <FormActions changes={changes} editing={editing} submitLabel="Save">
        <button type="submit">Create</button>
      </FormActions>
    </form>
  )
}

beforeEach(() => vi.clearAllMocks())

it("offers saving only while the record differs from what was saved", async () => {
  render(<Example editing />)
  const input = screen.getByLabelText("Name")
  const save = screen.getByRole("button", { name: "Save" })
  expect(save).toBeDisabled()
  await userEvent.type(input, "{Enter}")
  expect(submit).not.toHaveBeenCalled()
  await userEvent.type(input, "!")
  expect(save).toBeEnabled()
  await userEvent.click(save)
  expect(submit).toHaveBeenCalledWith("Saved!")
  expect(save).toBeDisabled()
})

it("restores the saved values on discard and can undo that", async () => {
  render(<Example editing />)
  const input = screen.getByLabelText("Name")
  await userEvent.type(input, "!")
  await userEvent.click(screen.getByRole("button", { name: "Discard" }))
  expect(input).toHaveValue("Saved")
  const options = vi.mocked(toast).mock.calls[0]?.[1] as unknown as {
    action: { onClick: () => void }
  }
  act(() => options.action.onClick())
  expect(input).toHaveValue("Saved!")
})

it("keeps the ordinary buttons when adding a record", () => {
  render(<Example editing={false} />)
  expect(screen.getByRole("button", { name: "Create" })).toBeEnabled()
  expect(screen.queryByRole("button", { name: "Discard" })).toBeNull()
})
