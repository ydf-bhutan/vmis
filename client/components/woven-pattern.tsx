import { useId } from "react"
import { cn } from "@/lib/utils"

/**
 * Backup of the earlier banner pattern, not currently used. To bring it back
 * everywhere, replace `banner-pattern.tsx` with:
 * `export { WovenPattern as BannerPattern } from "./woven-pattern"`
 *
 * Faint woven diamonds, after Bhutanese textiles. `banner` fades in towards the
 * right edge; `corner` is a small patch in the top right of a highlight card.
 * Keep it off list and form cards, where it would compete with the content.
 * The parent must be `relative`, and its content `relative` to sit above this.
 */
export function WovenPattern({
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
          "absolute top-0 right-0 opacity-25 dark:opacity-30",
          variant === "banner"
            ? "h-full w-3/4 max-w-2xl mask-l-from-10% mask-l-to-100%"
            : "size-28 mask-[radial-gradient(circle_at_top_right,black,transparent_70%)]"
        )}
      >
        <defs>
          <pattern id={id} width="40" height="40" patternUnits="userSpaceOnUse">
            <g stroke="currentColor" strokeWidth="4">
              <path d="M18 4h4M14 8h4m4 0h4M10 12h4m12 0h4M6 16h4m20 0h4M2 20h4m28 0h4M6 24h4m20 0h4M10 28h4m12 0h4M14 32h4m4 0h4M18 36h4" />
              <path
                d="M14 20h12M20 14v12M0 0h6M34 0h6M0 40h6M34 40h6M0 0v6M40 0v6M0 34v6M40 34v6"
                opacity=".6"
              />
            </g>
          </pattern>
        </defs>
        <rect width="100%" height="100%" fill={`url(#${id})`} />
      </svg>
    </div>
  )
}
