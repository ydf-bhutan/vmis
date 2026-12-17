import Image from "next/image"
import { cn } from "@/lib/utils"
import {
  bannerThemeSrc,
  resolveBannerTheme,
} from "@/features/events/lib/default-banners"

export const eventGridBannerSizes =
  "(min-width: 80rem) 25vw, (min-width: 64rem) 33vw, (min-width: 40rem) 50vw, 100vw"

/**
 * Shows the uploaded banner, or else the event's built-in design. Scenes
 * (ridgeline, arcs) anchor to the bottom edge; geometric designs pin their
 * shapes to the left and right edges inside the SVG, so they hold their
 * composition at any aspect ratio.
 */
export function EventBannerBackground({
  imageUrl,
  theme,
  seed,
}: {
  imageUrl?: string | null
  /** The event's saved built-in design. */
  theme?: string | null
  /** Picks a design when none is saved; pass the event title. */
  seed?: string | null
  /** Kept for existing callers; built-in designs are vectors. */
  sizes?: string
}) {
  if (imageUrl) {
    return (
      <div
        aria-hidden="true"
        className="absolute inset-0 bg-cover bg-center"
        style={{ backgroundImage: `url("${imageUrl}")` }}
      />
    )
  }

  const design = resolveBannerTheme(theme, seed)

  return (
    <div
      aria-hidden="true"
      className="absolute inset-0 overflow-hidden bg-muted dark:brightness-[0.8]"
    >
      <Image
        src={bannerThemeSrc(design.name)}
        alt=""
        fill
        unoptimized
        className={cn(
          "object-cover",
          design.scene ? "object-bottom" : "object-center"
        )}
      />
    </div>
  )
}
