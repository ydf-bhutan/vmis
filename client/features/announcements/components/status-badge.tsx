import { StatusBadge } from "@/components/ui/status-badge"
import type { AnnouncementStatus } from "../types/announcement"

export function AnnouncementStatusBadge({
  status,
}: {
  status: AnnouncementStatus
}) {
  return (
    <StatusBadge>
      {status.charAt(0) + status.slice(1).toLowerCase()}
    </StatusBadge>
  )
}
