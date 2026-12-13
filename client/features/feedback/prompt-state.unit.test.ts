import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"
import {
  activeUseMs,
  promptStorageKey,
  recordPromptSubmission,
  snoozePrompt,
  trackPromptVisit,
} from "./prompt-state"

const day = 86_400_000
const initialTime = new Date("2026-12-13T00:00:00Z").getTime()

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["Date"] })
  vi.setSystemTime(initialTime)
  // Each callback runs atomically under the same lock in the browser.
  vi.stubGlobal("navigator", {
    locks: {
      request: async (_key: string, callback: () => unknown) => callback(),
    },
  })
})

afterEach(() => {
  localStorage.clear()
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

function visit(
  account: string,
  { version = 1, elapsed = activeUseMs, newVisit = true, quiet = true } = {}
) {
  return trackPromptVisit(account, version, elapsed, newVisit, () => quiet)
}

describe("dashboard feedback frequency", () => {
  it("waits for a second visit, active time and an unblocked moment, then claims one tab", async () => {
    expect(await visit("account")).toBe(false)
    expect(await visit("account")).toBe(false)
    vi.setSystemTime(initialTime + 31_000)
    expect(await visit("account", { elapsed: activeUseMs - 1 })).toBe(false)
    expect(await visit("account", { newVisit: false, quiet: false })).toBe(
      false
    )
    expect(await Promise.all([visit("account"), visit("account")])).toEqual([
      true,
      false,
    ])
    expect(await visit("another-account")).toBe(false)
  })

  it("keeps a dismissal through new sessions and makes the account eligible again after 30 days", async () => {
    await visit("account")
    vi.setSystemTime(initialTime + 31_000)
    expect(await visit("account")).toBe(true)
    await snoozePrompt("account")
    vi.setSystemTime(initialTime + 29 * day)
    expect(await visit("account")).toBe(false)
    expect(await visit("account", { newVisit: false })).toBe(false)
    vi.setSystemTime(initialTime + 30 * day + 31_001)
    expect(await visit("account")).toBe(false)
    expect(await visit("account", { newVisit: false })).toBe(true)
  })

  it("suppresses only the submitted version and stores no answer values", async () => {
    await visit("account")
    await recordPromptSubmission("account", 1)
    vi.setSystemTime(initialTime + 31_000)
    expect(await visit("account")).toBe(false)
    expect(await visit("account", { version: 2, newVisit: false })).toBe(true)
    expect(
      JSON.parse(localStorage.getItem(promptStorageKey("account"))!)
    ).toEqual({
      lastActiveAt: initialTime + 31_000,
      lastVisitAt: initialTime + 31_000,
      shown: true,
      submittedVersion: 1,
      visits: 2,
    })
  })
})
