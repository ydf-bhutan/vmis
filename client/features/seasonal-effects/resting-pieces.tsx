"use client"

import { useRef } from "react"
import { pieceBrushes } from "./piece-brush"
import { Piece, restingPieces, type PieceSeason } from "./pieces"
import { useLedges } from "./use-ledges"

/** Petals or leaves that land on cards and buttons until they are flicked off. */
export function RestingPieces({ season }: { season: PieceSeason }) {
  const layer = useRef<HTMLDivElement>(null)
  const ledges = useLedges(layer, pieceBrushes[season])

  return (
    <div
      ref={layer}
      aria-hidden="true"
      data-slot="resting-pieces"
      className="pointer-events-none absolute inset-0 z-10 overflow-clip motion-reduce:hidden print:hidden"
    >
      {ledges.flatMap((ledge) =>
        restingPieces(season, ledge).map(
          ({ id, x, y, size, variety, rotate, delay }) => (
            <span
              key={id}
              data-piece={id}
              className="resting-piece absolute"
              style={{
                left: x - size / 2,
                top: y - size / 2,
                width: size,
                height: size,
                animationDelay: `${delay}s`,
              }}
            >
              <Piece season={season} variety={variety} rotate={rotate} />
            </span>
          )
        )
      )}
    </div>
  )
}
