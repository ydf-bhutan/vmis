import { useId } from "react"
import { cn } from "@/lib/utils"

/** One pelyab (endless knot): a flat, square-cornered ribbon woven through itself. */
const PELYAB =
  "M1 0V0.64M1 1.36V2.64M1 3.36V4M2 0V1.64M2 2.36V4M3 0V0.64M3 1.36V2.64M3 3.36V4M0 1H1.64M2.36 1H4M0 2H0.64M1.36 2H2.64M3.36 2H4M0 3H1.64M2.36 3H4M1 .5V0H2V.5M2 3.5V4H3V3.5M.5 1H0V2H.5M3.5 2H4V3H3.5M3 .5V0H4V1H3.5M1 3.5V4H0V3H.5"

/** Large and small knots alternate along each row and swap on the next one. */
const PELYABS = [
  { at: "96 52", scale: 9 },
  { at: "32 0", scale: 9 },
  { at: "32 104", scale: 9 },
  { at: "32 52", scale: 4 },
  { at: "96 0", scale: 4 },
  { at: "96 104", scale: 4 },
]

/**
 * Faint field of large and small pelyab knots that fills a surface of any size.
 * `banner` fades out from the right towards the text; `corner` is slightly
 * smaller and stays near the right edge of a card. Keep it off list and form
 * cards, where it would compete with the content.
 * The parent must be `relative`, and its content `relative` to sit above this.
 */
export function PelyabTilePattern({
  variant = "banner",
}: {
  variant?: "banner" | "corner"
}) {
  const id = useId()
  return (
    <div
      aria-hidden="true"
      data-slot="pelyab-tile-pattern"
      className="pointer-events-none absolute inset-0 overflow-hidden rounded-[inherit] text-pattern"
    >
      <svg
        className={cn(
          "absolute inset-0 size-full opacity-20 dark:opacity-25",
          variant === "banner"
            ? "mask-[linear-gradient(to_left,black_25%,transparent_78%)]"
            : "mask-[radial-gradient(ellipse_at_right,black_15%,transparent_58%)]"
        )}
      >
        <defs>
          <pattern
            id={id}
            y="-52"
            width="128"
            height="104"
            patternUnits="userSpaceOnUse"
            patternTransform={variant === "corner" ? "scale(0.85)" : undefined}
          >
            {PELYABS.map(({ at, scale }) => (
              <path
                key={at}
                d={PELYAB}
                fill="none"
                stroke="currentColor"
                strokeWidth=".5"
                transform={`translate(${at}) rotate(-45) scale(${scale}) translate(-2 -2)`}
              />
            ))}
          </pattern>
        </defs>
        {/* Measured from the middle of the right edge, so a row is always centred. */}
        <svg x="100%" y="50%" overflow="visible">
          <rect
            x="-2080"
            y="-920"
            width="2080"
            height="1840"
            fill={`url(#${id})`}
          />
        </svg>
      </svg>
    </div>
  )
}
