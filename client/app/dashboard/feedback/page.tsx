import { FeedbackPage } from "@/features/feedback/pages/feedback-page"
import { PermissionGate } from "@/features/permissions/components/permission-gate"

export default function Page() {
  return (
    <PermissionGate
      permissions={["feedback.submit", "feedback.view"]}
      mode="any"
    >
      <FeedbackPage />
    </PermissionGate>
  )
}
