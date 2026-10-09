import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { GnhPillarFormPage } from "@/features/gnh-pillars/pages/gnh-pillar-form-page"

export default function Page() {
  return (
    <PermissionGate permissions="gnh_pillars.create">
      <GnhPillarFormPage mode="create" />
    </PermissionGate>
  )
}
