import { useEffect, useState, type RefObject } from "react"
import { flushSync } from "react-dom"

/** The top edge of a card or button, measured from the decoration layer. */
export type Ledge = {
  id: number
  left: number
  top: number
  width: number
  button: boolean
}

const CONTENT = '[data-slot="dashboard-content"]'
/** Cards, notices and main buttons; `data-season-ledge` opts in anything else. */
const LEDGES =
  '[data-slot="card"], [data-slot="alert"], [data-season-ledge], [data-slot="button"][data-variant="default"]'
const MAX_LEDGES = 40
const SETTLE_MS = 200

/** Decorations move with the page, so skip parts that scroll or stick alone. */
function movesWithPage(element: Element, content: Element) {
  for (
    let node: Element | null = element;
    node && node !== content;
    node = node.parentElement
  ) {
    const { overflowY, position } = getComputedStyle(node)
    if (node !== element && /auto|scroll/.test(overflowY)) return false
    if (position === "sticky" || position === "fixed") return false
  }
  return true
}

/**
 * Finds the edges that decorations can rest on. Positions are read only when the
 * page content changes or resizes, never on scroll or per frame. The layer's
 * parent must be `relative` and contain the content. `interact` runs once per
 * layer and returns its cleanup; pass a function that never changes.
 */
export function useLedges(
  layer: RefObject<HTMLElement | null>,
  interact: (layer: HTMLElement, ledges: () => Ledge[]) => () => void
) {
  const [ledges, setLedges] = useState<Ledge[]>([])

  useEffect(() => {
    const surface = layer.current
    const parent = surface?.parentElement
    if (!parent) return
    let current: Ledge[] = []
    let elements: Element[] = []
    const stopInteraction = interact(surface, () => current)
    // A stable id per element keeps its decoration when others appear or move.
    const ids = new WeakMap<Element, number>()
    let nextId = 1
    let timer: ReturnType<typeof setTimeout> | undefined
    let watched: Element | null = null

    const measure = () => {
      const origin = surface.getBoundingClientRect()
      const content = parent.querySelector(CONTENT)
      if (content !== watched) {
        if (watched) resizes.unobserve(watched)
        if (content) resizes.observe(content)
        watched = content
      }
      const next: Ledge[] = []
      current = next
      elements = []
      for (const element of content?.querySelectorAll(LEDGES) ?? []) {
        if (next.length === MAX_LEDGES) break
        const box = element.getBoundingClientRect()
        if (box.width < 64 || !box.height || !movesWithPage(element, content!))
          continue
        const id = ids.get(element) ?? nextId++
        ids.set(element, id)
        elements.push(element)
        next.push({
          id,
          left: Math.round(box.left - origin.left),
          top: Math.round(box.top - origin.top),
          width: Math.round(box.width),
          button: element.matches('[data-slot="button"]'),
        })
      }
      setLedges(next)
    }
    const schedule = () => {
      clearTimeout(timer)
      timer = setTimeout(measure, SETTLE_MS)
    }
    const resizes = new ResizeObserver(schedule)
    const changes = new MutationObserver((records) => {
      // Ignore what the decorations draw themselves.
      if (records.every(({ target }) => surface.contains(target))) return
      // This runs before the next paint, so a decoration never outlives its
      // card, for example when another page opens.
      if (elements.some((element) => !element.isConnected)) flushSync(measure)
      schedule()
    })
    changes.observe(parent, { childList: true, subtree: true })
    schedule()
    return () => {
      clearTimeout(timer)
      resizes.disconnect()
      changes.disconnect()
      stopInteraction()
    }
  }, [layer, interact])

  return ledges
}
