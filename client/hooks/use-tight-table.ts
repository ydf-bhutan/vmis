"use client"

import { useEffect, useLayoutEffect, useRef } from "react"

/** Marks the table while its columns do not fit, so it shows cards instead. */
function fit(container: HTMLElement) {
  container.removeAttribute("data-tight")
  if (!container.closest("[data-beside-vimo]")) return
  // Both are read before the next paint, so the other layout is never seen.
  if (container.scrollWidth > container.clientWidth + 1)
    container.setAttribute("data-tight", "")
}

/**
 * Vimo takes space that the widest tables need. Beside it, a responsive table
 * whose columns do not fit becomes a list of cards, so that the status and the
 * actions at its end stay in view. Without Vimo such a table scrolls sideways.
 */
export function useTightTable(responsive = false) {
  const container = useRef<HTMLDivElement>(null)

  // Other rows can need another width.
  useLayoutEffect(() => {
    if (responsive && container.current) fit(container.current)
  })

  useEffect(() => {
    const element = container.current
    if (!responsive || !element || typeof ResizeObserver === "undefined") return
    let width = element.clientWidth
    const observer = new ResizeObserver(() => {
      // Cards are taller than rows; only a new width asks for another look.
      if (element.clientWidth === width) return
      width = element.clientWidth
      fit(element)
    })
    observer.observe(element)
    return () => observer.disconnect()
  }, [responsive])

  return container
}
