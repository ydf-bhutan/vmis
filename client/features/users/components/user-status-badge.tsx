import { Badge } from "@/components/ui/badge"
import type { ManagedUserStatus } from "@/features/users/types/managed-user"

const labels: Record<ManagedUserStatus, string> = {
  ACTIVE: "Active",
  INACTIVE: "Inactive",
  PENDING: "Pending",
}

export function UserStatusBadge({ status }: { status: ManagedUserStatus }) {
  return (
    <Badge
      variant={
        status === "ACTIVE"
          ? "active"
          : status === "INACTIVE"
            ? "inactive"
            : "outline"
      }
      className={
        status === "PENDING"
          ? "h-auto min-w-[76px] border-amber-200 bg-amber-50 px-2.5 py-1 text-amber-700"
          : undefined
      }
    >
      {labels[status]}
    </Badge>
  )
}
