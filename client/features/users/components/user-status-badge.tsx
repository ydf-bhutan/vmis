import type { ManagedUserStatus } from "@/features/users/types/managed-user"

const statusClasses: Record<ManagedUserStatus, string> = {
  ACTIVE: "border-emerald-200 bg-emerald-50 text-emerald-700",
  INACTIVE: "border-border bg-muted/30 text-muted-foreground",
  PENDING: "border-amber-200 bg-amber-50 text-amber-700",
}

const labels: Record<ManagedUserStatus, string> = {
  ACTIVE: "Active",
  INACTIVE: "Inactive",
  PENDING: "Pending",
}

export function UserStatusBadge({ status }: { status: ManagedUserStatus }) {
  return (
    <span
      className={`inline-flex min-w-[76px] items-center justify-center rounded-full border px-2.5 py-1 text-center text-xs ${statusClasses[status]}`}
    >
      {labels[status]}
    </span>
  )
}
