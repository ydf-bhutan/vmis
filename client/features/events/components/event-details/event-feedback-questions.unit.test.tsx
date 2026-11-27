import { render, screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { expect, it, vi } from "vitest"

import { EventQuestionEditor } from "./event-feedback-questions"

it("removes an added choice and saves the remaining choices", async () => {
  const user = userEvent.setup()
  const onApply = vi.fn()
  render(
    <EventQuestionEditor
      isNew={false}
      question={{
        id: "question-1",
        prompt: "What could we improve?",
        response_type: "SINGLE_CHOICE",
        required: false,
        options: ["Schedule", "Venue"],
        rating_max: 5,
      }}
      onApply={onApply}
      onCancel={vi.fn()}
    />
  )
  const editor = screen.getByRole("region", { name: "Edit question" })
  expect(
    within(editor).getByRole("button", { name: "Remove option 1" })
  ).toBeDisabled()
  await user.click(within(editor).getByRole("button", { name: "Add option" }))
  await user.type(
    within(editor).getByRole("textbox", { name: "Option 3" }),
    "Food"
  )
  await user.click(
    within(editor).getByRole("button", { name: "Remove option 2" })
  )
  expect(within(editor).getByRole("textbox", { name: "Option 2" })).toHaveValue(
    "Food"
  )
  await user.click(
    within(editor).getByRole("button", { name: "Update question" })
  )
  expect(onApply).toHaveBeenCalledWith(
    expect.objectContaining({ options: ["Schedule", "Food"] })
  )
})
