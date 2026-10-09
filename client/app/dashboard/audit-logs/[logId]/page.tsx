import { Suspense } from "react"
import { AuditLogDetailsPage } from "@/features/audit-logs/pages/audit-log-details-page"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { AuditLoading } from "@/features/audit-logs/components/audit-query-state"
export default function Page() {
  return (
    <PermissionGate permissions="audit_logs.read">
      <Suspense fallback={<AuditLoading />}>
        <AuditLogDetailsPage />
      </Suspense>
    </PermissionGate>
  )
}
