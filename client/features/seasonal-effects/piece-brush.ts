import { restingPieces, type PieceSeason } from "./pieces"
import { distanceToStroke, trackStrokes } from "./pointer-strokes"
import type { Ledge } from "./use-ledges"

const REACH = 20
const RETURN_MS = 20_000

/** Lets the pointer flick resting pieces away; each settles again later. */
function createPieceBrush(
  season: PieceSeason,
  layer: HTMLElement,
  ledges: () => Ledge[]
) {
  const away = new WeakSet<Element>()
  const timers = new Set<ReturnType<typeof setTimeout>>()

  function flick(element: Element, push: number) {
    away.add(element)
    const spin = (push < 0 ? -1 : 1) * (160 + Math.random() * 200)
    const flight = element.animate(
      [
        { transform: "none", opacity: 1 },
        {
          transform: `translate(${push * 0.55}px, ${-18 - Math.random() * 22}px) rotate(${spin * 0.5}deg)`,
          opacity: 1,
          offset: 0.4,
        },
        {
          transform: `translate(${push}px, ${50 + Math.random() * 40}px) rotate(${spin}deg)`,
          opacity: 0,
        },
      ],
      { duration: 1100, easing: "ease-out", fill: "forwards" }
    )
    const timer = setTimeout(
      () => {
        timers.delete(timer)
        away.delete(element)
        flight.cancel()
        element.animate(
          [
            { transform: "translateY(-16px)", opacity: 0 },
            { transform: "none", opacity: 1 },
          ],
          { duration: 1200, easing: "ease-out" }
        )
      },
      RETURN_MS * (1 + Math.random())
    )
    timers.add(timer)
  }

  const stopTracking = trackStrokes(layer, (start, end) => {
    for (const ledge of ledges()) {
      if (
        Math.max(start.y, end.y) < ledge.top - REACH * 2 ||
        Math.min(start.y, end.y) > ledge.top + REACH * 2
      )
        continue
      for (const piece of restingPieces(season, ledge)) {
        if (distanceToStroke(piece, start, end) > REACH) continue
        const element = layer.querySelector(`[data-piece="${piece.id}"]`)
        // Skip pieces already flying and those that have not landed yet.
        if (!element || away.has(element)) continue
        if (Number(getComputedStyle(element).opacity) < 0.5) continue
        const speed = (end.x - start.x) * 2.5 || (Math.random() - 0.5) * 60
        flick(element, Math.max(-130, Math.min(130, speed)))
      }
    }
  })
  return () => {
    stopTracking()
    timers.forEach(clearTimeout)
  }
}

/** One fixed function per season, as `useLedges` needs. */
export const pieceBrushes = {
  spring: (layer: HTMLElement, ledges: () => Ledge[]) =>
    createPieceBrush("spring", layer, ledges),
  autumn: (layer: HTMLElement, ledges: () => Ledge[]) =>
    createPieceBrush("autumn", layer, ledges),
}
