import type { ComponentProps } from "react"
import { Badge } from "@/components/ui/badge"
import { cn } from "cn"

// Status is communicated by its label; every domain shares the standard geometry.
export function StatusBadge({
  className,
  ...props
}: Omit<ComponentProps<typeof Badge>, "variant">) {
  return (
    <Badge
      {...props}
      variant="outline"
      className={cn("bg-card", className)}
      data-status-badge=""
    />
  )
}
