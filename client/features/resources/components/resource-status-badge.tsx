import { Badge } from "@/components/ui/badge"
import type { ResourceStatus } from "../types/resource"

export function ResourceStatusBadge({
  status,
  draftLabel = "Draft",
}: {
  status: ResourceStatus
  draftLabel?: string
}) {
  return (
    <Badge
      variant={status === "ACTIVE" ? "active" : "outline"}
      className={
        status === "ACTIVE"
          ? undefined
          : status === "ARCHIVED"
            ? "text-muted-foreground"
            : "border-amber-200 bg-amber-50 text-amber-700"
      }
    >
      {status === "ACTIVE"
        ? "Active"
        : status === "ARCHIVED"
          ? "Archived"
          : draftLabel}
    </Badge>
  )
}
