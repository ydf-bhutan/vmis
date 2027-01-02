import { useId } from "react"
import { cn } from "@/lib/utils"

/** One endless knot: a single strand woven over and under itself. */
const KNOT =
  "M1 0V0.7M1 1.3V2.7M1 3.3V4M2 0V1.7M2 2.3V4M3 0V0.7M3 1.3V2.7M3 3.3V4M0 1H1.7M2.3 1H4M0 2H0.7M1.3 2H2.7M3.3 2H4M0 3H1.7M2.3 3H4M1 0a.5.5 0 0 1 1 0M2 4a.5.5 0 0 0 1 0M0 1a.5.5 0 0 0 0 1M4 2a.5.5 0 0 1 0 1M3 0v-.2q0-.3.3-.3h.9q.3 0 .3.3v.9q0 .3-.3.3H4M1 4v.2q0 .3-.3.3h-.9q-.3 0-.3-.3v-.9q0-.3.3-.3H0"

/**
 * Backup of an earlier banner pattern, not currently used. To bring it back
 * everywhere, replace `banner-pattern.tsx` with:
 * `export { FriezePattern as BannerPattern } from "./frieze-pattern"`
 *
 * Faint Bhutanese frieze: carved timber windows alternating with endless knots
 * under a cornice, along the bottom right of a surface. `banner` fades out
 * towards the text; `corner` is a smaller row for highlight cards. Keep it off
 * list and form cards, where it would compete with the content.
 * The parent must be `relative`, and its content `relative` to sit above this.
 */
export function FriezePattern({
  variant = "banner",
}: {
  variant?: "banner" | "corner"
}) {
  const id = useId()
  return (
    <div
      aria-hidden="true"
      data-slot="banner-pattern"
      className="pointer-events-none absolute inset-0 overflow-hidden rounded-[inherit] text-primary"
    >
      <svg
        className={cn(
          "absolute right-0 bottom-0 opacity-30 dark:opacity-35",
          variant === "banner"
            ? "h-[68px] w-3/4 max-w-2xl mask-l-from-45% mask-l-to-100%"
            : "h-[42px] w-44 mask-l-from-45% mask-l-to-100%"
        )}
      >
        <defs>
          <pattern id={id} width="80" height="68" patternUnits="userSpaceOnUse">
            <g fill="currentColor">
              <path d="M0 0h80v3H0zM0 65.5h80V68H0z" opacity=".7" />
              <path
                d="M2 6h6v5H2zM22 6h6v5h-6zM42 6h6v5h-6zM62 6h6v5h-6z"
                opacity=".8"
              />
              <path
                d="M12 6h6v5h-6zM32 6h6v5h-6zM52 6h6v5h-6zM72 6h6v5h-6z"
                opacity=".45"
              />
              <path d="M0 14h80v2H0z" opacity=".6" />
              <path
                fillRule="evenodd"
                d="M42 19h36v46.5H42zM47 65.5V37q0-5 5-5 0-4 4-4 1-4 4-5 3 1 4 5 4 0 4 4 5 0 5 5v28.5z"
                opacity=".6"
              />
              <path d="M59 41h2v24.5h-2zM47 49h26v2H47z" opacity=".5" />
            </g>
            <path
              d={KNOT}
              fill="none"
              stroke="currentColor"
              strokeWidth=".38"
              transform="translate(20 41) rotate(-45) scale(6.4) translate(-2 -2)"
            />
          </pattern>
        </defs>
        {/* Drawn leftwards from the right edge so the row always ends whole. */}
        <svg x="100%" overflow="visible">
          <rect
            x="-720"
            width="720"
            height="68"
            fill={`url(#${id})`}
            transform={variant === "corner" ? "scale(0.62)" : undefined}
          />
        </svg>
      </svg>
    </div>
  )
}
