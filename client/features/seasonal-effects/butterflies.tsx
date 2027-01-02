"use client"

import { useCallback, useLayoutEffect, useRef } from "react"
import { BUTTERFLY_SIZE, createFlock, type Flock } from "./butterfly-flock"
import { useLedges, type Ledge } from "./use-ledges"

const COLORS = ["#f0b429", "#5b9bd8", "#ee8439", "#a883dc"]

/** A few butterflies that rest on cards and buttons and shy away from the pointer. */
export function Butterflies() {
  const layer = useRef<HTMLDivElement>(null)
  const flock = useRef<Flock | null>(null)
  const start = useCallback((element: HTMLElement, ledges: () => Ledge[]) => {
    const started = createFlock(element, ledges)
    flock.current = started
    return () => {
      started.stop()
      flock.current = null
    }
  }, [])
  const ledges = useLedges(layer, start)
  // Follow the cards before the next paint when they move or disappear.
  useLayoutEffect(() => flock.current?.follow(), [ledges])

  return (
    <div
      ref={layer}
      aria-hidden="true"
      data-slot="butterflies"
      className="pointer-events-none absolute inset-0 z-10 overflow-clip motion-reduce:hidden print:hidden"
    >
      {COLORS.map((color, index) => (
        <span
          key={color}
          data-butterfly=""
          className={
            index % 2 === 1
              ? "absolute top-0 left-0 max-sm:hidden"
              : "absolute top-0 left-0"
          }
          style={{
            width: BUTTERFLY_SIZE,
            height: BUTTERFLY_SIZE,
            // Waits outside the page until the flock brings it in.
            transform: "translate(-60px, -60px)",
          }}
        >
          <span
            className="butterfly-wings absolute inset-0"
            style={{ animationDelay: `-${index * 0.9}s` }}
          >
            <svg viewBox="0 0 24 24" className="size-full overflow-visible">
              <path
                d="M12 11C10 5 5 2 2 4 0 6 2 12 12 13 22 12 24 6 22 4 19 2 14 5 12 11Z"
                fill={color}
              />
              <path
                d="M12 12C6 12 3 15 5 19 7 22 11 19 12 14 13 19 17 22 19 19 21 15 18 12 12 12Z"
                fill={color}
              />
              <path
                d="M12 12C6 12 3 15 5 19 7 22 11 19 12 14 13 19 17 22 19 19 21 15 18 12 12 12Z"
                fill="#00000024"
              />
              <g fill="#ffffff99">
                <circle cx="5" cy="6.5" r="1.3" />
                <circle cx="19" cy="6.5" r="1.3" />
              </g>
            </svg>
          </span>
          <svg
            viewBox="0 0 24 24"
            className="absolute inset-0 size-full overflow-visible fill-none stroke-[#4a3b33] dark:stroke-[#c9ced8]"
            strokeLinecap="round"
          >
            <path d="M12 8.5V17" strokeWidth="1.8" />
            <path d="M12 8.5 10 5M12 8.5 14 5" strokeWidth="0.8" />
          </svg>
        </span>
      ))}
    </div>
  )
}
