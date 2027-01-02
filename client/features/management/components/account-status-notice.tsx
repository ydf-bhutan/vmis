import { StatusBadge } from "@/components/ui/status-badge"
import { workflowLabel } from "../lib/workflow"

/** Directories call out accounts that need attention; active accounts stay quiet. */
export function AccountStatusNotice({ status }: { status?: string | null }) {
  return !status || status === "ACTIVE" ? null : (
    <>
      <span className="sr-only">Account status: </span>
      <StatusBadge>{workflowLabel(status)}</StatusBadge>
    </>
  )
}
