import { StatusBadge } from "@/components/ui/status-badge"
import type { AuditLogStatus } from "@/features/audit-logs/types/audit-log"

export function AuditStatusBadge({ status }: { status: AuditLogStatus }) {
  return (
    <StatusBadge>{status === "SUCCESS" ? "Successful" : "Failed"}</StatusBadge>
  )
}
