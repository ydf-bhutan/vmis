import { describe, expect, it } from "vitest"
import type { PermissionCode } from "@/features/permissions/types/permission"
import { suggestionsFor } from "./suggestions"

const event = "0b6f7f8e-4f53-4c1f-9f7a-3d2d5b1e9a10"
const having = (...granted: PermissionCode[]) => {
  const set = new Set(granted)
  return (needs: readonly PermissionCode[]) =>
    needs.every((permission) => set.has(permission))
}
const texts = (pathname: string, can: ReturnType<typeof having>) =>
  suggestionsFor(pathname, can).map((suggestion) => suggestion.text)

describe("Vimo suggested questions", () => {
  const volunteer = having(
    "assistant.personal.use",
    "assistant.guidance.use",
    "activities.read",
    "hours.read"
  )

  it("offers only questions the account can ask", () => {
    expect(texts("/dashboard/assistant", volunteer)).toEqual([
      "What needs my attention today?",
      "What's on my schedule this week?",
      "Find volunteer events I can join",
      "How many service hours have I verified?",
    ])
    expect(texts("/dashboard", having("assistant.guidance.use"))).toEqual([
      "How do I update my profile photo?",
    ])
    expect(texts("/dashboard", having())).toEqual([])
  })

  it("puts the question about the open page first", () => {
    const [first] = texts(`/dashboard/volunteer-events/${event}`, volunteer)
    expect(first).toBe("Can I join this event?")
    expect(texts("/dashboard/volunteer-events", volunteer)).not.toContain(first)
  })

  it("includes staff questions for coordinators and reporting staff", () => {
    const staff = having(
      "assistant.coordination.use",
      "assistant.reporting.use",
      "events.read"
    )
    expect(texts("/dashboard", staff)).toEqual([
      "Which of my events are coming up?",
      "Compare verified participation last month with the month before",
    ])
  })
})
