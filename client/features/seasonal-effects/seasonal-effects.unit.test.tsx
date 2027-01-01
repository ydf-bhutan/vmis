import { act, fireEvent, render } from "@testing-library/react"
import { afterEach, beforeEach, expect, it, vi } from "vitest"
import { defaultAppearance } from "@/features/appearance/lib/appearance"
import { decoratedSeason } from "./season"
import { SeasonalEffects } from "./seasonal-effects"

const state = vi.hoisted(() => ({ value: {} as Record<string, unknown> }))
vi.mock("@/features/appearance/hooks/use-appearance", () => ({
  useAppearance: () => state.value,
}))

const switchedOn = { ...defaultAppearance, seasonal_effects: true }
const snow = () => document.querySelector('[data-slot="snowfall"]')

beforeEach(() => {
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    }
  )
  vi.useFakeTimers({ toFake: ["Date"] })
  vi.setSystemTime("2026-12-31T06:00:00Z")
  state.value = { appearance: switchedOn, ready: true }
})
afterEach(() => {
  vi.useRealTimers()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

it.each([
  ["2026-11-30T17:59:00Z", "autumn"],
  ["2026-11-30T18:00:00Z", "winter"],
  ["2027-02-28T17:59:00Z", "winter"],
  ["2027-02-28T18:00:00Z", "spring"],
  ["2027-05-31T17:59:00Z", "spring"],
  ["2027-05-31T18:00:00Z", "summer"],
  ["2027-08-31T17:59:00Z", "summer"],
  ["2027-08-31T18:00:00Z", "autumn"],
])("follows Bhutan's seasons at %s", (now, expected) => {
  expect(decoratedSeason(new Date(now))).toBe(expected)
})

it("snows in winter without getting in the way", () => {
  render(<SeasonalEffects />)
  expect(snow()).toHaveAttribute("aria-hidden", "true")
  expect(snow()).toHaveClass("pointer-events-none")
})

it.each([
  ["the account has not turned effects on", defaultAppearance],
  ["motion is reduced", { reduce_motion: true }],
])("does not snow when %s", (_, change) => {
  state.value = {
    appearance: { ...switchedOn, ...change },
    ready: true,
  }
  render(<SeasonalEffects />)
  expect(snow()).toBeNull()
})

it("shows nothing before the account loads", () => {
  state.value = { appearance: switchedOn, ready: false }
  render(<SeasonalEffects />)
  expect(snow()).toBeNull()
})

it("rests butterflies on cards until the pointer comes near", async () => {
  vi.useFakeTimers({ now: new Date("2027-07-01T06:00:00Z") })
  const animate = vi.fn(() => ({ cancel: vi.fn() }) as unknown as Animation)
  Element.prototype.animate = animate
  vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(
    function (this: Element) {
      if (this.matches('[data-slot="card"]'))
        return new DOMRect(20, this.id === "low" ? 400 : 100, 700, 90)
      return new DOMRect(0, 0, 800, 600)
    }
  )
  const page = (cards: string[]) => (
    <main>
      <SeasonalEffects />
      <div data-slot="dashboard-content">
        {cards.map((id) => (
          <div key={id} id={id} data-slot="card" />
        ))}
      </div>
    </main>
  )
  const { rerender } = render(page(["high", "low"]))
  const flying = () => document.querySelectorAll("[data-flying]").length
  await act(() => vi.advanceTimersByTimeAsync(300))
  await act(() => vi.advanceTimersByTimeAsync(16_000))
  expect(animate).toHaveBeenCalledTimes(4)
  expect(flying()).toBe(0)

  const butterfly = document.querySelector<HTMLElement>("[data-butterfly]")!
  const spot = () => butterfly.style.transform.match(/-?[\d.]+/g)!.map(Number)
  const [x, y] = spot()
  // The high and low card edges, less the part that stands above them.
  expect([84, 384]).toContain(y)
  const moveTo = async (clientX: number, clientY: number) => {
    fireEvent.pointerMove(window, { clientX, clientY })
    await act(() => vi.advanceTimersByTimeAsync(20))
  }
  await moveTo(x + 10, 250)
  expect(flying()).toBe(0)
  await moveTo(x + 10, y + 10)
  expect(butterfly).toHaveAttribute("data-flying")
  expect(spot()[1]).toBe(y === 84 ? 384 : 84)

  // On a page without cards they leave instead of hanging in the air.
  await act(() => vi.advanceTimersByTimeAsync(10_000))
  rerender(page([]))
  await act(async () => {})
  expect(flying()).toBe(4)
  await act(() => vi.advanceTimersByTimeAsync(10_000))
  expect(flying()).toBe(0)
  expect([-30, 810]).toContain(spot()[0])
})

it("shows the picked season whatever the date", () => {
  const pick = (season: string) => {
    state.value = { appearance: { ...switchedOn, season }, ready: true }
  }
  const pieces = () => document.querySelector('[data-slot="falling-pieces"]')
  pick("spring")
  const { rerender } = render(<SeasonalEffects />)
  expect(snow()).toBeNull()
  const petals = pieces()
  expect(petals).not.toBeNull()
  pick("autumn")
  rerender(<SeasonalEffects />)
  expect(pieces()).not.toBeNull()
  expect(pieces()).not.toBe(petals)
  pick("winter")
  rerender(<SeasonalEffects />)
  expect(snow()).not.toBeNull()
  expect(pieces()).toBeNull()
})

it("settles on cards and main buttons, but not on parts that scroll", async () => {
  vi.useFakeTimers({ now: new Date("2026-12-31T06:00:00Z") })
  vi.spyOn(Element.prototype, "getBoundingClientRect").mockReturnValue(
    new DOMRect(20, 100, 300, 90)
  )
  const page = (extra: boolean) => (
    <main>
      <SeasonalEffects />
      <div data-slot="dashboard-content">
        <div data-slot="card">
          <button data-slot="button" data-variant="default" />
          <button data-slot="button" data-variant="outline" />
        </div>
        <div style={{ overflowY: "auto" }}>
          <div data-slot="card" />
        </div>
        {extra && <div data-season-ledge="" />}
      </div>
    </main>
  )
  const drifts = () => document.querySelectorAll(".snow-drift")
  const { rerender } = render(page(false))
  await act(() => vi.advanceTimersByTimeAsync(300))
  expect(drifts()).toHaveLength(2)
  const first = drifts()[0]
  rerender(page(true))
  await act(() => vi.advanceTimersByTimeAsync(300))
  expect(drifts()).toHaveLength(3)
  expect(drifts()[0]).toBe(first)
})

it("lets the pointer brush snow off, then slowly brings it back", async () => {
  vi.useFakeTimers({ now: new Date("2026-12-31T06:00:00Z") })
  Element.prototype.animate = vi.fn(() => ({}) as Animation)
  vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(
    function (this: Element) {
      return this.matches('[data-slot="card"]')
        ? new DOMRect(20, 100, 300, 90)
        : new DOMRect(0, 0, 800, 600)
    }
  )
  render(
    <main>
      <SeasonalEffects />
      <div data-slot="dashboard-content">
        <div data-slot="card" />
      </div>
    </main>
  )
  await act(() => vi.advanceTimersByTimeAsync(300))
  const shape = () =>
    document.querySelector("[data-drift] path")?.getAttribute("d")
  const full = shape()
  const moveTo = async (clientX: number, clientY: number) => {
    fireEvent.pointerMove(window, { clientX, clientY })
    await act(() => vi.advanceTimersByTimeAsync(20))
  }

  await moveTo(150, 300)
  expect(shape()).toBe(full)
  // A fast stroke that lands on either side of the edge still clears it.
  await moveTo(150, 20)
  const cleared = shape()
  expect(cleared).not.toBe(full)
  await act(() => vi.advanceTimersByTimeAsync(15_000))
  expect(shape()).toBe(cleared)
  await act(() => vi.advanceTimersByTimeAsync(75_000))
  expect(shape()).toBe(full)
})

it("drops the snow of the previous page at once", async () => {
  vi.useFakeTimers({ now: new Date("2026-12-31T06:00:00Z") })
  vi.spyOn(Element.prototype, "getBoundingClientRect").mockReturnValue(
    new DOMRect(20, 100, 300, 90)
  )
  const page = (name: string) => (
    <main>
      <SeasonalEffects />
      <div data-slot="dashboard-content">
        {name === "first" && <div data-slot="card" />}
        <p>{name}</p>
      </div>
    </main>
  )
  const { rerender } = render(page("first"))
  await act(() => vi.advanceTimersByTimeAsync(300))
  expect(document.querySelectorAll(".snow-drift")).toHaveLength(1)
  rerender(page("second"))
  // Only microtasks run here: no timer has fired yet.
  await act(async () => {})
  expect(document.querySelectorAll(".snow-drift")).toHaveLength(0)
})

it("keeps snow on its card while the page gets narrower", async () => {
  let resize = () => {}
  vi.stubGlobal(
    "ResizeObserver",
    class {
      constructor(callback: () => void) {
        resize = callback
      }
      observe() {}
      unobserve() {}
      disconnect() {}
    }
  )
  vi.useFakeTimers({ now: new Date("2026-12-31T06:00:00Z") })
  let width = 700
  vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(
    () => new DOMRect(20, 100, width, 90)
  )
  render(
    <main>
      <SeasonalEffects />
      <div data-slot="dashboard-content">
        <div data-slot="card" />
      </div>
    </main>
  )
  await act(() => vi.advanceTimersByTimeAsync(300))
  const drift = document.querySelector(".snow-drift")!
  expect(drift).toHaveAttribute("width", "700")
  width = 400
  act(resize)
  // No timer has fired, so the wide snow is never painted over Vimo.
  expect(document.querySelector(".snow-drift")).toBe(drift)
  expect(drift).toHaveAttribute("width", "400")
})

it("grows brushed snow back at the width its card has now", async () => {
  let resize = () => {}
  vi.stubGlobal(
    "ResizeObserver",
    class {
      constructor(callback: () => void) {
        resize = callback
      }
      observe() {}
      unobserve() {}
      disconnect() {}
    }
  )
  vi.useFakeTimers({ now: new Date("2026-12-31T06:00:00Z") })
  Element.prototype.animate = vi.fn(() => ({}) as Animation)
  let width = 700
  vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(
    function (this: Element) {
      return this.matches('[data-slot="card"]')
        ? new DOMRect(20, 100, width, 90)
        : new DOMRect(0, 0, 800, 600)
    }
  )
  render(
    <main>
      <SeasonalEffects />
      <div data-slot="dashboard-content">
        <div data-slot="card" />
      </div>
    </main>
  )
  await act(() => vi.advanceTimersByTimeAsync(300))
  const reach = () => {
    const path = document.querySelector("[data-drift] path")!.getAttribute("d")!
    return Math.max(
      ...path
        .slice(1, -1)
        .split("L")
        .map((point) => parseFloat(point))
    )
  }
  for (const clientY of [300, 20]) {
    fireEvent.pointerMove(window, { clientX: 150, clientY })
    await act(() => vi.advanceTimersByTimeAsync(20))
  }
  expect(reach()).toBeGreaterThan(600)
  width = 400
  act(resize)
  expect(reach()).toBeLessThanOrEqual(400)
  for (let second = 0; second < 90; second += 5) {
    await act(() => vi.advanceTimersByTimeAsync(5_000))
    expect(reach()).toBeLessThanOrEqual(400)
  }
})

it("follows a card that a text moved, also while Vimo is writing", async () => {
  vi.useFakeTimers({ now: new Date("2026-12-31T06:00:00Z") })
  let top = 100
  vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(
    function (this: Element) {
      return this.matches('[data-slot="card"]')
        ? new DOMRect(20, top, 300, 90)
        : new DOMRect(0, 0, 800, 600)
    }
  )
  const page = (text: string, reply: number) => (
    <main>
      <SeasonalEffects />
      <div data-slot="dashboard-content">
        <p>{text}</p>
        <div data-slot="card" />
      </div>
      <aside>
        {Array.from({ length: reply }, (_, index) => (
          <p key={index} />
        ))}
      </aside>
    </main>
  )
  const { rerender } = render(page("short", 0))
  await act(() => vi.advanceTimersByTimeAsync(300))
  const edge = () =>
    parseFloat(document.querySelector<HTMLElement>(".snow-drift")!.style.top)
  const before = edge()
  top = 160
  for (let reply = 1; reply <= 6; reply++) {
    rerender(page("a longer text", reply))
    await act(() => vi.advanceTimersByTimeAsync(100))
  }
  expect(edge()).toBe(before + 60)
})

it("turns a flying butterfly once the page rests, not on every step", async () => {
  let resize = () => {}
  vi.stubGlobal(
    "ResizeObserver",
    class {
      constructor(callback: () => void) {
        resize = callback
      }
      observe() {}
      unobserve() {}
      disconnect() {}
    }
  )
  vi.useFakeTimers({ now: new Date("2027-07-01T06:00:00Z") })
  const animate = vi.fn(() => ({ cancel: vi.fn() }) as unknown as Animation)
  Element.prototype.animate = animate
  let width = 700
  vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(
    function (this: Element) {
      return this.matches('[data-slot="card"]')
        ? new DOMRect(20, 300, width, 90)
        : new DOMRect(0, 0, 800, 600)
    }
  )
  render(
    <main>
      <SeasonalEffects />
      <div data-slot="dashboard-content">
        <div data-slot="card" />
      </div>
    </main>
  )
  // The first butterfly is on its way.
  await act(() => vi.advanceTimersByTimeAsync(300))
  await act(() => vi.advanceTimersByTimeAsync(400))
  expect(animate).toHaveBeenCalledOnce()
  for (width = 680; width > 400; width -= 20) {
    act(resize)
    await act(() => vi.advanceTimersByTimeAsync(16))
  }
  expect(animate).toHaveBeenCalledOnce()
  await act(() => vi.advanceTimersByTimeAsync(220))
  expect(animate).toHaveBeenCalledTimes(2)
})

it.each([
  ["spring", "2027-04-01T06:00:00Z"],
  ["autumn", "2027-10-01T06:00:00Z"],
])(
  "flicks resting %s pieces away and lets them settle again",
  async (_, now) => {
    vi.useFakeTimers({ now: new Date(now) })
    const cancel = vi.fn()
    const animate = vi.fn(() => ({ cancel }) as unknown as Animation)
    Element.prototype.animate = animate
    vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(
      function (this: Element) {
        return this.matches('[data-slot="card"]')
          ? new DOMRect(20, 100, 600, 90)
          : new DOMRect(0, 0, 800, 600)
      }
    )
    render(
      <main>
        <SeasonalEffects />
        <div data-slot="dashboard-content">
          <div data-slot="card" />
        </div>
      </main>
    )
    await act(() => vi.advanceTimersByTimeAsync(300))
    expect(snow()).toBeNull()
    expect(document.querySelector('[data-slot="falling-pieces"]')).toHaveClass(
      "pointer-events-none"
    )
    expect(document.querySelectorAll("[data-piece]")).toHaveLength(4)
    const moveTo = async (clientX: number, clientY: number) => {
      fireEvent.pointerMove(window, { clientX, clientY })
      await act(() => vi.advanceTimersByTimeAsync(20))
    }

    await moveTo(0, 300)
    await moveTo(780, 300)
    expect(animate).not.toHaveBeenCalled()
    await moveTo(780, 98)
    await moveTo(0, 98)
    expect(animate).toHaveBeenCalledTimes(4)
    // Pieces already in the air are left alone.
    await moveTo(780, 98)
    expect(animate).toHaveBeenCalledTimes(4)
    await act(() => vi.advanceTimersByTimeAsync(41_000))
    expect(cancel).toHaveBeenCalledTimes(4)

    // Two taps brush only where they land, not the line between them.
    animate.mockClear()
    const tap = async (clientX: number, clientY: number) => {
      fireEvent.touchStart(window, { touches: [{ clientX, clientY }] })
      await act(() => vi.advanceTimersByTimeAsync(20))
      fireEvent.touchEnd(window)
    }
    await tap(0, 98)
    await tap(780, 98)
    expect(animate).not.toHaveBeenCalled()
    const piece = document.querySelector<HTMLElement>("[data-piece]")!
    await tap(parseFloat(piece.style.left) + 5, 98)
    expect(animate).toHaveBeenCalled()
  }
)
