import { forwardRef } from "react"
import type { LucideProps } from "lucide-react"
import { cn } from "@/lib/utils"

/**
 * Vimo's mark, usable wherever a Lucide icon is: a pelyab ribbon folded through
 * itself into a V, with a diamond above it. It also reads as a person with
 * raised arms. It takes the surrounding text color, like other icons.
 */
export const VimoMark = forwardRef<SVGSVGElement, LucideProps>(
  function VimoMark(
    { size = 24, color = "currentColor", className, ...props },
    ref
  ) {
    return (
      <svg
        aria-hidden="true"
        {...props}
        ref={ref}
        width={size}
        height={size}
        viewBox="1.5 1.7 21 21"
        fill="none"
        className={cn("shrink-0 overflow-visible", className)}
      >
        {/* The matching round-joined stroke softens every corner. */}
        <path
          d="M3.49 3.78L16.91 17.2L12 22.11L7.09 17.2L9.38 14.91L10.09 15.62L8.51 17.2L12 20.69L15.49 17.2L2.78 4.49ZM14.62 11.09L21.22 4.49L20.51 3.78L13.91 10.38ZM12 2.27L14.13 4.4L12 6.53L9.87 4.4Z"
          fill={color}
          stroke={color}
          strokeWidth={1.8}
          strokeLinejoin="round"
        />
      </svg>
    )
  }
)
