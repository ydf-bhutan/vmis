import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { FocusAreasPage } from "@/features/focus-areas/pages/focus-areas-page"

export default function Page() {
  return (
    <PermissionGate permissions="focus_areas.read">
      <FocusAreasPage />
    </PermissionGate>
  )
}
