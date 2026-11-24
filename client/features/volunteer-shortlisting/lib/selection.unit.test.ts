import { describe, expect, it } from "vitest"
import { selectedMembers, toggleSelection } from "./selection"
const rows = [
  {
    user_id: "a",
    username: "a",
    name: "A",
    location: null,
    verified_participation_hours: null,
    shortlisted: false,
  },
  {
    user_id: "b",
    username: "b",
    name: "B",
    location: null,
    shortlisted: true,
    verified_participation_hours: null,
  },
]
describe("shortlist page selection", () => {
  it("separates additions from existing members", () => {
    const selected = new Set(["a", "b"])
    expect(selectedMembers(rows, selected, false)).toEqual(["a"])
    expect(selectedMembers(rows, selected, true)).toEqual(["b"])
  })
  it("ignores selected ids which are no longer visible", () =>
    expect(selectedMembers(rows, new Set(["old-id"]), false)).toEqual([]))
  it("toggles without mutating existing selection", () => {
    const old = new Set(["a"])
    const added = toggleSelection(old, "b", true)
    expect([...old]).toEqual(["a"])
    expect([...added]).toEqual(["a", "b"])
    expect([...toggleSelection(added, "a", false)]).toEqual(["b"])
  })
})
