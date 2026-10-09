import { CircleCheck, CircleX, CircleHelp } from "lucide-react"
import type { AuditLogStatus } from "@/features/audit-logs/types/audit-log"

export function AuditStatusBadge({ status }: { status: AuditLogStatus }) {
  const success = status === "SUCCESS"
  const failed = status === "FAILED"
  const Icon = success ? CircleCheck : failed ? CircleX : CircleHelp
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium whitespace-nowrap ${success ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300" : failed ? "bg-red-100 text-red-700 dark:bg-red-950 dark:text-red-300" : "bg-muted text-muted-foreground"}`}
    >
      <Icon className="size-3" />
      {success ? "Successful" : failed ? "Failed" : status}
    </span>
  )
}
