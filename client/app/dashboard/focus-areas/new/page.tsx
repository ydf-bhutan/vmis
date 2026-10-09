import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { FocusAreaFormPage } from "@/features/focus-areas/pages/focus-area-form-page"

export default function Page() {
  return (
    <PermissionGate permissions="focus_areas.create">
      <FocusAreaFormPage mode="create" />
    </PermissionGate>
  )
}
