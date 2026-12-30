import { expect, it } from "vitest"

import { canReviewEvent } from "./event-review"

it.each([
  ["another person's event", "someone-else", ["events.approve"], true],
  ["their own event", "me", ["events.approve"], false],
  [
    "their own event with all areas",
    "me",
    ["events.approve", "events.manage_all"],
    true,
  ],
  ["no approval permission", "someone-else", ["events.manage_all"], false],
])("reviewing %s", (_, owner, held, expected) => {
  expect(
    canReviewEvent({ created_by_user_id: owner }, "me", (code) =>
      held.includes(code)
    )
  ).toBe(expected)
})
