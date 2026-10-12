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
      variant="outline"
      className={
        status === "ACTIVE"
          ? "border-emerald-200 bg-emerald-50 text-emerald-700"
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
