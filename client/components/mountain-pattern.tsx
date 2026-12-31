import { cn } from "@/lib/utils"

/**
 * Backup of an earlier banner pattern, not currently used. To bring it back
 * everywhere, replace `banner-pattern.tsx` with:
 * `export { MountainPattern as BannerPattern } from "./mountain-pattern"`
 *
 * Faint layered mountain ridges along the bottom right of a surface. `banner`
 * fades out towards the text; `corner` is a smaller range for highlight cards.
 * Keep it off list and form cards, where it would compete with the content.
 * The parent must be `relative`, and its content `relative` to sit above this.
 */
export function MountainPattern({
  variant = "banner",
}: {
  variant?: "banner" | "corner"
}) {
  return (
    <div
      aria-hidden="true"
      data-slot="banner-pattern"
      className="pointer-events-none absolute inset-0 overflow-hidden rounded-[inherit] text-primary"
    >
      <svg
        viewBox="0 0 560 104"
        fill="currentColor"
        className={cn(
          "absolute right-0 bottom-0 max-w-none opacity-25 dark:opacity-30",
          variant === "banner" ? "h-17 mask-l-from-30% mask-l-to-100%" : "h-11"
        )}
      >
        <path
          opacity=".35"
          d="M0 104 90 58l40 20 90-58 60 40 90-60 80 54 50-28 60 38v40Z"
        />
        <path
          opacity=".5"
          d="M80 104l80-34 50 20 100-48 70 38 90-50 90 58v16Z"
        />
        <path opacity=".7" d="M200 104l70-24 60 18 90-34 70 28 70-22v34Z" />
      </svg>
    </div>
  )
}
