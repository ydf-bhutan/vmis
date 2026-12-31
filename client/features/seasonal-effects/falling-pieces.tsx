import type { CSSProperties } from "react"
import { noise, spread } from "./noise"
import { Piece, pieceSize, type PieceSeason } from "./pieces"

const COUNT = 14

/**
 * A few petals or leaves swinging down the page. Like the snow, CSS runs one
 * transform animation per piece, so nothing is scripted or laid out while they
 * fall. They never take clicks and stay below dialogs and menus.
 */
export function FallingPieces({ season }: { season: PieceSeason }) {
  return (
    <div
      aria-hidden="true"
      data-slot="falling-pieces"
      className="pointer-events-none fixed inset-0 z-30 overflow-hidden contain-strict motion-reduce:hidden print:hidden"
    >
      {Array.from({ length: COUNT }, (_, index) => {
        const variety = noise(index + 1)
        const fall = 22 + spread(index + 1, 0.5497) * 14
        return (
          <span
            key={index}
            className={
              index % 2 === 1
                ? "falling-piece absolute top-0 aspect-square max-sm:hidden"
                : "falling-piece absolute top-0 aspect-square"
            }
            style={
              {
                left: `${(spread(index + 1, 0.8192) * 100).toFixed(1)}%`,
                width: `${pieceSize(season, variety)}px`,
                opacity: (0.6 + variety * 0.3).toFixed(2),
                "--piece-sway": `${((index % 2 ? 1 : -1) * (28 + variety * 40)).toFixed(0)}px`,
                "--piece-turn": `${(35 + variety * 50).toFixed(0)}deg`,
                animationDuration: `${fall.toFixed(1)}s`,
                // Negative delays start them already spread down the page.
                animationDelay: `-${(spread(index + 1, 0.6711) * fall).toFixed(1)}s`,
              } as CSSProperties
            }
          >
            <Piece season={season} variety={variety} rotate={index * 77} />
          </span>
        )
      })}
    </div>
  )
}
