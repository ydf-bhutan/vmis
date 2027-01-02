import type { Ledge } from "./use-ledges"
import { noise } from "./noise"

/** Petals in spring and leaves in autumn share everything but their look. */
export type PieceSeason = "spring" | "autumn"

const looks = {
  spring: {
    colors: ["#f4a9c0", "#f7bfd1", "#ec93b0"],
    outline: "M12 22C4 17 3 8 8 3L12 6.5 16 3C21 8 20 17 12 22Z",
    vein: "M12 20V13",
    size: 9,
  },
  autumn: {
    colors: ["#dd8a2e", "#c95f24", "#e3ad3b", "#b84f2c"],
    outline: "M12 2C19 7 19 14 12 20 5 14 5 7 12 2Z",
    vein: "M12 6V24M12 12L15.5 9M12 15.5L8.5 12.5",
    size: 13,
  },
} as const

/** `variety` from 0 to 1 varies the size and picks the colour. */
export function pieceSize(season: PieceSeason, variety: number) {
  return Math.round(looks[season].size * (1 + variety * 0.45))
}

export function Piece({
  season,
  variety,
  rotate = 0,
}: {
  season: PieceSeason
  variety: number
  rotate?: number
}) {
  const { colors, outline, vein } = looks[season]
  return (
    <svg
      viewBox="0 0 24 24"
      className="size-full overflow-visible"
      style={{ transform: `rotate(${rotate}deg)` }}
    >
      <path
        d={outline}
        fill={colors[Math.floor(variety * colors.length) % colors.length]}
      />
      <path
        d={vein}
        fill="none"
        stroke="#00000038"
        strokeWidth="1.2"
        strokeLinecap="round"
      />
    </svg>
  )
}

/** Where a few pieces lie along an edge; more on wide cards, few on buttons. */
export function restingPieces(season: PieceSeason, ledge: Ledge) {
  const count = ledge.button
    ? ledge.id % 2
    : Math.min(6, 1 + Math.floor(ledge.width / 200))
  return Array.from({ length: count }, (_, index) => {
    const seed = ledge.id * 13 + index
    const variety = noise(seed * 7)
    const size = pieceSize(season, variety)
    const along = (index + 0.15 + noise(seed) * 0.7) / count
    return {
      id: `${ledge.id}-${index}`,
      variety,
      size,
      x: Math.round(ledge.left + 14 + along * (ledge.width - 28)),
      // Lying pieces sit on the edge and overlap it slightly.
      y: Math.round(ledge.top - size * 0.22),
      // Mostly flat, pointing left or right.
      rotate: Math.round(
        (noise(seed * 3) > 0.5 ? 90 : -90) + (noise(seed * 5) - 0.5) * 50
      ),
      delay: Math.round(noise(seed * 11) * 45),
    }
  })
}
