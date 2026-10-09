import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { GnhPillarsPage } from "@/features/gnh-pillars/pages/gnh-pillars-page"

export default function Page() {
  return (
    <PermissionGate permissions="gnh_pillars.read">
      <GnhPillarsPage />
    </PermissionGate>
  )
}
