import { FeedbackSettingsPage } from "@/features/feedback/pages/feedback-settings-page"
import { PermissionGate } from "@/features/permissions/components/permission-gate"

export default function Page() {
  return (
    <PermissionGate permissions={["feedback.settings.manage"]}>
      <FeedbackSettingsPage />
    </PermissionGate>
  )
}
