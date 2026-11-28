import { StatusBadge } from "@/components/ui/status-badge"
import type { ResourceStatus } from "../types/resource"

export function ResourceStatusBadge({
  status,
  draftLabel = "Draft",
}: {
  status: ResourceStatus
  draftLabel?: string
}) {
  return (
    <StatusBadge>
      {status === "ACTIVE"
        ? "Active"
        : status === "ARCHIVED"
          ? "Archived"
          : draftLabel}
    </StatusBadge>
  )
}
