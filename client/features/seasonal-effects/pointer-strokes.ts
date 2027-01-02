export type Point = { x: number; y: number }

/** How near a stroke passed to a point. */
export function distanceToStroke(point: Point, start: Point, end: Point) {
  const dx = end.x - start.x
  const dy = end.y - start.y
  const length = dx * dx + dy * dy
  const along = length
    ? ((point.x - start.x) * dx + (point.y - start.y) * dy) / length
    : 0
  const nearest = Math.min(1, Math.max(0, along))
  return Math.hypot(
    point.x - start.x - dx * nearest,
    point.y - start.y - dy * nearest
  )
}

/**
 * Reports how the mouse or a finger moved across a layer, as one line per frame
 * at most. Touch events are needed too: pointer events stop once a page scrolls.
 * It listens passively, so clicks and scrolling are untouched.
 */
export function trackStrokes(
  layer: HTMLElement,
  onStroke: (start: Point, end: Point) => void
) {
  let pointer: Point | null = null
  let previous: Point | null = null
  let frame = 0

  function report() {
    frame = 0
    const origin = layer.getBoundingClientRect()
    // Hidden, for example because the device asks for reduced motion.
    if (!pointer || !origin.width) return
    const end = { x: pointer.x - origin.left, y: pointer.y - origin.top }
    const start = previous ?? end
    previous = end
    onStroke(start, end)
  }
  function moveTo({ clientX, clientY }: { clientX: number; clientY: number }) {
    pointer = { x: clientX, y: clientY }
    frame ||= requestAnimationFrame(report)
  }
  function move(event: PointerEvent) {
    if (event.pointerType !== "touch") moveTo(event)
  }
  function touch(event: TouchEvent) {
    // A new touch must not continue from where the last one ended.
    if (event.type === "touchstart") lift()
    if (event.touches.length === 1) moveTo(event.touches[0])
  }
  // A stroke must not continue from where the pointer last left the page.
  function lift() {
    previous = null
  }

  window.addEventListener("pointermove", move, { passive: true })
  window.addEventListener("touchstart", touch, { passive: true })
  window.addEventListener("touchmove", touch, { passive: true })
  window.addEventListener("scroll", lift, { passive: true, capture: true })
  document.documentElement.addEventListener("pointerleave", lift)
  return () => {
    window.removeEventListener("pointermove", move)
    window.removeEventListener("touchstart", touch)
    window.removeEventListener("touchmove", touch)
    window.removeEventListener("scroll", lift, { capture: true })
    document.documentElement.removeEventListener("pointerleave", lift)
    cancelAnimationFrame(frame)
  }
}
