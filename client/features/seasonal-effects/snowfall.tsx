import type { CSSProperties } from "react"
import { spread } from "./noise"

const FLAKES = Array.from({ length: 40 }, (_, index) => {
  // Near flakes are larger, clearer and faster than distant ones.
  const depth = spread(index + 1, 0.5497) ** 1.6
  const fall = 32 - depth * 16
  return {
    left: `${(spread(index + 1, 0.8192) * 100).toFixed(1)}%`,
    width: `${(3 + depth * 6).toFixed(1)}px`,
    opacity: (0.55 + depth * 0.4).toFixed(2),
    "--snow-sway": `${((index % 3 ? 1 : -1) * (14 + depth * 26)).toFixed(0)}px`,
    animationDuration: `${fall.toFixed(1)}s`,
    // Negative delays start the flakes already spread down the page.
    animationDelay: `-${(spread(index + 1, 0.6711) * fall).toFixed(1)}s`,
  } as CSSProperties
})

/**
 * Sparse, slow snow over the page. CSS moves it with transforms only, so it
 * needs no script, layout or repaint while running. It never takes clicks, sits
 * below dialogs and menus, and small screens show half as much.
 */
export function Snowfall() {
  return (
    <div
      aria-hidden="true"
      data-slot="snowfall"
      className="pointer-events-none fixed inset-0 z-30 overflow-hidden contain-strict motion-reduce:hidden print:hidden"
    >
      {FLAKES.map((style, index) => (
        <span
          key={index}
          className={
            index % 2 === 1
              ? "snowflake absolute top-0 aspect-square max-sm:hidden"
              : "snowflake absolute top-0 aspect-square"
          }
          style={style}
        />
      ))}
    </div>
  )
}
