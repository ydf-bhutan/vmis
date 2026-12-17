import type { ReactNode } from "react"
import { cn } from "@/lib/utils"

/**
 * Circular progress (activity-ring style). Decorative by default; callers
 * expose the value through text or an owning progressbar element.
 */
export function ProgressRing({
  value,
  strokeWidth = 8,
  className,
  children,
}: {
  /** 0–100. An empty ring keeps a start dot so it reads as "ready to fill". */
  value: number
  /** In viewBox units (the ring is drawn in a 100 × 100 box). */
  strokeWidth?: number
  className?: string
  children?: ReactNode
}) {
  const radius = 50 - strokeWidth / 2
  const circumference = 2 * Math.PI * radius
  const visual = Math.max(Math.min(100, Math.max(0, value)) / 100, 0.01)

  return (
    <span
      className={cn("relative grid shrink-0 place-items-center", className)}
    >
      <svg
        aria-hidden="true"
        viewBox="0 0 100 100"
        className="absolute inset-0 size-full -rotate-90"
      >
        <circle
          cx="50"
          cy="50"
          r={radius}
          fill="none"
          strokeWidth={strokeWidth}
          stroke="var(--border)"
        />
        <circle
          cx="50"
          cy="50"
          r={radius}
          fill="none"
          strokeWidth={strokeWidth}
          stroke="var(--primary-button)"
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={circumference * (1 - visual)}
          className="motion-safe:transition-[stroke-dashoffset] motion-safe:duration-1000 motion-safe:ease-out"
        />
      </svg>
      {children}
    </span>
  )
}
