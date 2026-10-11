import { Badge } from "@/components/ui/badge"
import type { AnnouncementStatus } from "../types/announcement"

const styles: Record<AnnouncementStatus, string> = {
  DRAFT:
    "border-slate-200 bg-slate-50 text-slate-700 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-300",
  SCHEDULED:
    "border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-900 dark:bg-amber-950 dark:text-amber-200",
  PUBLISHED:
    "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-900 dark:bg-emerald-950 dark:text-emerald-300",
  ARCHIVED:
    "border-zinc-200 bg-zinc-100 text-zinc-600 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300",
}
export function AnnouncementStatusBadge({
  status,
}: {
  status: AnnouncementStatus
}) {
  return (
    <Badge variant="outline" className={styles[status]}>
      {status.charAt(0) + status.slice(1).toLowerCase()}
    </Badge>
  )
}
