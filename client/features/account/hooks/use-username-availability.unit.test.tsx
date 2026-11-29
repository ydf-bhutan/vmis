import { useQuery } from "@tanstack/react-query"
import { renderHook } from "@testing-library/react"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import {
  useUsernameAvailability,
  usernameAvailabilityKey,
  usernameSchema,
} from "./use-username-availability"

vi.mock("@tanstack/react-query", () => ({ useQuery: vi.fn() }))
vi.mock("../api/account-api", () => ({ checkUsernameAvailability: vi.fn() }))
vi.mock("@/features/locations/hooks/use-debounced-value", () => ({
  useDebouncedValue: vi.fn(),
}))

beforeEach(() => {
  vi.mocked(useQuery).mockReset()
  vi.mocked(useDebouncedValue).mockReset()
  vi.mocked(useQuery).mockReturnValue({
    data: undefined,
    isPending: false,
    isFetching: false,
    isError: false,
    refetch: vi.fn(),
  } as never)
})

describe("username availability input", () => {
  it("normalizes a valid username before availability checks", () => {
    expect(usernameSchema.parse("  Volunteer.Name_1  ")).toBe(
      "volunteer.name_1"
    )
  })

  it("rejects short, oversized, and unsupported usernames", () => {
    expect(usernameSchema.safeParse("ab").success).toBe(false)
    expect(usernameSchema.safeParse("a".repeat(101)).success).toBe(false)
    expect(usernameSchema.safeParse("bad name!").success).toBe(false)
  })

  it("scopes availability data to the account and normalized username", () => {
    expect(usernameAvailabilityKey("account-1", "volunteer")).toEqual([
      "users",
      "username-availability",
      "account-1",
      "volunteer",
    ])
  })

  it("does not request the unchanged or invalid username", () => {
    vi.mocked(useDebouncedValue).mockImplementation((value) => value)
    const { result, rerender } = renderHook(
      ({ value }) =>
        useUsernameAvailability("account-1", value, "current", true),
      { initialProps: { value: "Current" } }
    )
    expect(result.current.unchanged).toBe(true)
    rerender({ value: "bad name!" })
    expect(result.current.error).toBeTruthy()
    expect(
      vi.mocked(useQuery).mock.calls.every(([options]) => !options.enabled)
    ).toBe(true)
  })

  it("hides a previous result while a changed username is being debounced", () => {
    vi.mocked(useDebouncedValue).mockReturnValue("first")
    vi.mocked(useQuery).mockReturnValue({
      data: { username: "first", available: true },
      isPending: false,
      isFetching: false,
      isError: false,
      refetch: vi.fn(),
    } as never)
    const { result, rerender } = renderHook(
      ({ value }) =>
        useUsernameAvailability("account-1", value, "current", true),
      { initialProps: { value: "first" } }
    )
    expect(result.current.result?.available).toBe(true)
    rerender({ value: "second" })
    expect(result.current.result).toBeUndefined()
    expect(result.current.checking).toBe(true)
    expect(vi.mocked(useQuery).mock.lastCall?.[0].enabled).toBe(false)
  })
})
