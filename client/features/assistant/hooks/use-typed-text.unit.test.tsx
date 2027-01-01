import { act, renderHook } from "@testing-library/react"
import { afterEach, beforeEach, expect, it, vi } from "vitest"
import { typedEnd, useTypedText } from "./use-typed-text"

const sentence = "Keep the receipt and ask your coordinator first. ".repeat(4)
let reducedMotion = false

beforeEach(() => {
  reducedMotion = false
  vi.useFakeTimers()
  vi.stubGlobal("matchMedia", () => ({
    matches: reducedMotion,
    addEventListener: () => {},
    removeEventListener: () => {},
  }))
})
afterEach(() => vi.useRealTimers())

function typed(text: string, live: boolean) {
  return renderHook((props) => useTypedText(props.text, props.live), {
    initialProps: { text, live },
  })
}

it("types a sentence that arrives at once, also after the reply ends", () => {
  const { result, rerender } = typed("", true)
  rerender({ text: sentence, live: true })
  expect(result.current).toEqual({ text: "", typing: true })
  act(() => void vi.advanceTimersByTime(100))
  const early = result.current.text
  expect(early.length).toBeGreaterThan(0)
  expect(early.length).toBeLessThan(sentence.length)
  rerender({ text: sentence, live: false })
  expect(result.current.text).toBe(early)
  act(() => void vi.advanceTimersByTime(1500))
  expect(result.current).toEqual({ text: sentence, typing: false })
})

it("shows saved replies at once and starts again after a retry", () => {
  const { result, rerender } = typed(sentence, false)
  expect(result.current).toEqual({ text: sentence, typing: false })
  rerender({ text: "", live: true })
  rerender({ text: sentence, live: true })
  expect(result.current).toEqual({ text: "", typing: true })
})

it("does not animate when the user prefers reduced motion", () => {
  reducedMotion = true
  const { result, rerender } = typed("", true)
  rerender({ text: sentence, live: true })
  expect(result.current).toEqual({ text: sentence, typing: false })
})

it("never cuts through a link, bold text, a table row or an emoji", () => {
  const link = "See [Events](/dashboard/events) now"
  expect(typedEnd(link, 6)).toBe(link.indexOf(" now"))
  expect(typedEnd(link, 2)).toBe(2)
  expect(typedEnd("For **two days** now", 6)).toBe(16)
  expect(typedEnd("| a | b |\n| c | d |", 2)).toBe(9)
  expect(typedEnd("Hi 🌱 there", 4)).toBe(5)
  expect(typedEnd("Hi", 9)).toBe(2)
})
