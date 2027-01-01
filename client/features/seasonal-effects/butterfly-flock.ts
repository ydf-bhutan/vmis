import { distanceToStroke, trackStrokes, type Point } from "./pointer-strokes"
import type { Ledge } from "./use-ledges"

export const BUTTERFLY_SIZE = 20

/** How close the pointer may come before a resting butterfly leaves. */
const SHY_OF_POINTER = 45
const REST_MS = 20_000
const STEPS = 14
/** A flight turns to its moved card once the page has come to rest. */
const RETARGET_MS = 200

type Spot = Point & { turn: number }
type Butterfly = {
  element: HTMLElement
  /** Where it rests or is heading, kept relative so it follows the card. */
  perch: { ledge: number; along: number; turn: number } | null
  spot: Spot | null
  flight: Animation | null
  flying: boolean
  timer: ReturnType<typeof setTimeout> | undefined
  retarget: ReturnType<typeof setTimeout> | undefined
}

export type Flock = { follow: () => void; stop: () => void }

const between = (low: number, high: number) =>
  low + Math.random() * (high - low)
const distance = (a: Point, b: Point) => Math.hypot(a.x - b.x, a.y - b.y)
const place = ({ x, y, turn }: Spot) =>
  `translate(${(x - BUTTERFLY_SIZE / 2).toFixed(1)}px, ${(y - BUTTERFLY_SIZE / 2).toFixed(1)}px) rotate(${turn.toFixed(0)}deg)`

/**
 * Moves the butterflies between edges. Each flight is one transform animation
 * handed to the browser, so nothing is scripted per frame.
 */
export function createFlock(layer: HTMLElement, ledges: () => Ledge[]): Flock {
  let pointer: Point | null = null
  const flock = [
    ...layer.querySelectorAll<HTMLElement>("[data-butterfly]"),
  ].map((element): Butterfly => ({
    element,
    perch: null,
    spot: null,
    flight: null,
    flying: false,
    timer: undefined,
    retarget: undefined,
  }))

  function spotOf({ perch }: Butterfly): Spot | null {
    const ledge = perch && ledges().find(({ id }) => id === perch.ledge)
    if (!perch || !ledge) return null
    return {
      x: ledge.left + 16 + perch.along * (ledge.width - 32),
      y: ledge.top - BUTTERFLY_SIZE * 0.3,
      turn: perch.turn,
    }
  }

  /** The visible part of the page, measured from the layer. */
  function view() {
    const box = layer.getBoundingClientRect()
    return { top: -box.top, bottom: window.innerHeight - box.top, box }
  }

  /** Picks a visible edge away from the pointer and the other butterflies. */
  function choosePerch(butterfly: Butterfly) {
    const { top, bottom } = view()
    const visible = ledges().filter(
      (ledge) => ledge.top > top + BUTTERFLY_SIZE && ledge.top < bottom
    )
    const options = visible.length ? visible : ledges()
    const previous = butterfly.perch?.ledge
    butterfly.perch = null
    for (let attempt = 0; options.length && attempt < 16; attempt++) {
      const ledge = options[Math.floor(Math.random() * options.length)]
      butterfly.perch = {
        ledge: ledge.id,
        along: Math.random(),
        turn: between(-35, 35),
      }
      const spot = spotOf(butterfly)!
      const clear =
        (options.length === 1 || ledge.id !== previous) &&
        (!pointer || distance(spot, pointer) > SHY_OF_POINTER * 3) &&
        flock.every(
          (other) =>
            other === butterfly ||
            !other.spot ||
            distance(spot, other.spot) > BUTTERFLY_SIZE * 3
        )
      if (clear) return
    }
  }

  function currentPosition({ element, spot }: Butterfly): Point {
    const { top, bottom, box } = view()
    if (!spot)
      return {
        x: Math.random() < 0.5 ? -BUTTERFLY_SIZE : box.width + BUTTERFLY_SIZE,
        y: between(top, bottom),
      }
    const { left, top: y, width, height } = element.getBoundingClientRect()
    return { x: left + width / 2 - box.left, y: y + height / 2 - box.top }
  }

  /** Flutters along a curve to its perch, or out of the page without one. */
  function fly(butterfly: Butterfly, startled = false) {
    const { element } = butterfly
    const { box } = view()
    const from = currentPosition(butterfly)
    const perched = spotOf(butterfly)
    const to = perched ?? {
      x: from.x < box.width / 2 ? -BUTTERFLY_SIZE : box.width + BUTTERFLY_SIZE,
      y: Math.max(0, from.y - 80),
      turn: 0,
    }
    const bend = {
      x: (from.x + to.x) / 2 + between(-90, 90),
      y: Math.max(
        BUTTERFLY_SIZE,
        Math.min(from.y, to.y) - between(50, startled ? 160 : 110)
      ),
    }
    const lean = Math.sign(to.x - from.x) * 30
    const path = Array.from({ length: STEPS + 1 }, (_, step) => {
      const t = step / STEPS
      const point = (axis: "x" | "y") =>
        (1 - t) ** 2 * from[axis] +
        2 * t * (1 - t) * bend[axis] +
        t ** 2 * to[axis]
      // The bobbing fades out towards both ends for a soft take-off and landing.
      const bob = Math.sin(step * 2.2) * 9 * Math.sin(Math.PI * t)
      return {
        transform: place({
          x: point("x"),
          y: point("y") + bob,
          turn: lean * (1 - t) + to.turn * t + bob,
        }),
      }
    })
    const duration = Math.min(
      9000,
      Math.max(1600, (distance(from, to) / (startled ? 190 : 90)) * 1000)
    )

    clearTimeout(butterfly.timer)
    clearTimeout(butterfly.retarget)
    butterfly.flight?.cancel()
    element.style.transform = place(to)
    element.setAttribute("data-flying", "")
    butterfly.spot = to
    butterfly.flying = true
    butterfly.flight = element.animate(path, {
      duration,
      easing: startled
        ? "cubic-bezier(0.2, 0.6, 0.4, 1)"
        : "cubic-bezier(0.4, 0, 0.4, 1)",
    })
    butterfly.timer = setTimeout(() => {
      // Its card moved during the last moments of the flight.
      const now = perched && spotOf(butterfly)
      if (now && distance(now, to) >= 1) return fly(butterfly)
      butterfly.flying = false
      butterfly.flight = null
      element.removeAttribute("data-flying")
      if (perched) rest(butterfly)
      else butterfly.spot = null
    }, duration)
  }

  function moveOn(butterfly: Butterfly, startled = false) {
    choosePerch(butterfly)
    fly(butterfly, startled)
  }

  function rest(butterfly: Butterfly) {
    butterfly.timer = setTimeout(
      () => moveOn(butterfly),
      REST_MS * between(1, 2.5)
    )
  }

  /** Keeps every butterfly with its card after the page changed. */
  function follow() {
    flock.forEach((butterfly, index) => {
      const spot = spotOf(butterfly)
      if (spot && butterfly.spot) {
        if (distance(spot, butterfly.spot) < 1) return
        if (butterfly.flying) {
          clearTimeout(butterfly.retarget)
          butterfly.retarget = setTimeout(() => fly(butterfly), RETARGET_MS)
          return
        }
        butterfly.spot = spot
        butterfly.element.style.transform = place(spot)
      } else if (butterfly.spot) {
        // Its card is gone. One already leaving needs a new edge to turn back.
        if (ledges().length || !butterfly.flying || butterfly.perch)
          moveOn(butterfly)
      } else if (ledges().length) {
        // They arrive one after another.
        clearTimeout(butterfly.timer)
        butterfly.timer = setTimeout(
          () => ledges().length && moveOn(butterfly),
          300 + index * 1400
        )
      }
    })
  }

  const stopTracking = trackStrokes(layer, (start, end) => {
    pointer = end
    for (const butterfly of flock) {
      if (butterfly.flying || !butterfly.spot) continue
      if (distanceToStroke(butterfly.spot, start, end) <= SHY_OF_POINTER)
        moveOn(butterfly, true)
    }
  })

  return {
    follow,
    stop() {
      stopTracking()
      for (const { timer, retarget, flight } of flock) {
        clearTimeout(timer)
        clearTimeout(retarget)
        flight?.cancel()
      }
    },
  }
}
