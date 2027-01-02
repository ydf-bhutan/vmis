import { trackStrokes } from "./pointer-strokes"
import { driftColumns, driftDepth, snowDriftPath } from "./snow-drift-path"
import type { Ledge } from "./use-ledges"

const REACH = 18
const REGROW_DELAY_MS = 20_000
const REGROW_MS = 60_000
const REGROW_TICK_MS = 1_500
const MAX_PUFFS = 14

type Brushed = { drift: Ledge; path: Element; levels: number[]; at: number }

/**
 * Lets the pointer sweep settled snow away, redrawing only the drifts it touches. Brushed snow returns slowly; the timer for that runs
 * only while some is missing.
 */
export function createSnowBrush(layer: HTMLElement, drifts: () => Ledge[]) {
  const brushed = new Map<number, Brushed>()
  let regrowth: ReturnType<typeof setInterval> | undefined
  let puffs = 0

  const redraw = ({ drift, path, levels }: Brushed) =>
    path.setAttribute(
      "d",
      snowDriftPath(drift.width, driftDepth(drift), drift.id, levels)
    )

  function puff(x: number, y: number) {
    if (puffs >= MAX_PUFFS) return
    puffs++
    const flake = document.createElement("span")
    const size = 3 + Math.random() * 4
    flake.className = "snowflake absolute"
    flake.style.cssText = `animation:none;left:${x}px;top:${y}px;width:${size}px;height:${size}px`
    layer.append(flake)
    const drop = `translate(${(Math.random() - 0.5) * 40}px, ${30 + Math.random() * 45}px)`
    flake.animate([{ opacity: 1 }, { opacity: 0, transform: drop }], {
      duration: 600 + Math.random() * 400,
      easing: "ease-in",
    }).onfinish = () => {
      flake.remove()
      puffs--
    }
  }

  function brush(drift: Ledge, from: number, to: number) {
    let state = brushed.get(drift.id)
    if (state?.drift.width !== drift.width || !state.path.isConnected) {
      const path = layer.querySelector(`[data-drift="${drift.id}"] path`)
      if (!path) return
      const levels = Array<number>(driftColumns(drift.width)).fill(1)
      state = { drift, path, levels, at: 0 }
      brushed.set(drift.id, state)
    }
    const { levels } = state
    const spacing = drift.width / (levels.length - 1)
    let removed = false
    for (let column = 0; column < levels.length; column++) {
      const x = drift.left + column * spacing
      // Clears fully under the pointer and thins out towards the sides.
      const distance = Math.max(from - x, x - to, 0) / REACH
      const left = Math.max(0, distance * 2 - 1)
      if (left < levels[column]) {
        removed ||= levels[column] > 0.3
        levels[column] = left
      }
    }
    state.at = Date.now()
    if (!removed) return
    redraw(state)
    for (let count = 0; count < 3; count++)
      puff(from + Math.random() * (to - from), drift.top)
    regrowth ??= setInterval(regrow, REGROW_TICK_MS)
  }

  function regrow() {
    const widths = new Map(drifts().map(({ id, width }) => [id, width]))
    for (const [id, state] of brushed) {
      // A card that changed its width already has a new, full drift. Drawing the
      // old one again would reach past the card.
      if (!state.path.isConnected || widths.get(id) !== state.drift.width)
        brushed.delete(id)
      else if (Date.now() - state.at >= REGROW_DELAY_MS) {
        state.levels = state.levels.map((level) =>
          Math.min(1, level + REGROW_TICK_MS / REGROW_MS)
        )
        redraw(state)
        if (state.levels.every((level) => level === 1)) brushed.delete(id)
      }
    }
    if (brushed.size) return
    clearInterval(regrowth)
    regrowth = undefined
  }

  const stopTracking = trackStrokes(layer, (start, end) => {
    for (const drift of drifts()) {
      // Follow the whole stroke, so a fast move does not jump over the snow.
      const above = drift.top - driftDepth(drift) - 4
      const below = drift.top + 8
      if (Math.max(start.y, end.y) < above || Math.min(start.y, end.y) > below)
        continue
      const at = (y: number) =>
        start.y === end.y
          ? null
          : start.x + ((end.x - start.x) * (y - start.y)) / (end.y - start.y)
      const inside = [start, end]
        .filter(({ y }) => y >= above && y <= below)
        .map(({ x }) => x)
      for (const y of [above, below]) {
        const x = at(y)
        const crosses = (start.y - y) * (end.y - y) < 0
        if (x !== null && crosses) inside.push(x)
      }
      const from = Math.min(...inside)
      const to = Math.max(...inside)
      if (to < drift.left || from > drift.left + drift.width) continue
      brush(
        drift,
        Math.max(from, drift.left),
        Math.min(to, drift.left + drift.width)
      )
    }
  })
  return () => {
    stopTracking()
    clearInterval(regrowth)
  }
}
