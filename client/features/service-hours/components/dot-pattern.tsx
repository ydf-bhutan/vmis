import { useId } from "react"
import { cn } from "@/lib/utils"

/** Decorative dot grid drawn with an SVG pattern (flat colour, no gradients). */
export function DotPattern({ className }: { className?: string }) {
  const id = `dots-${useId().replace(/[^a-zA-Z0-9_-]/g, "")}`

  return (
    <svg
      aria-hidden="true"
      className={cn(
        "pointer-events-none absolute inset-0 size-full",
        className
      )}
    >
      <defs>
        <pattern id={id} width="14" height="14" patternUnits="userSpaceOnUse">
          <circle cx="2" cy="2" r="1.25" fill="var(--border)" />
        </pattern>
      </defs>
      <rect width="100%" height="100%" fill={`url(#${id})`} />
    </svg>
  )
}
