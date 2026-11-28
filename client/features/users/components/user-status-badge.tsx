import { StatusBadge } from "@/components/ui/status-badge"
import type { ManagedUserStatus } from "@/features/users/types/managed-user"

const labels: Record<ManagedUserStatus, string> = {
  ACTIVE: "Active",
  INACTIVE: "Inactive",
  PENDING: "Pending",
}

export function UserStatusBadge({ status }: { status: ManagedUserStatus }) {
  return <StatusBadge>{labels[status]}</StatusBadge>
}
