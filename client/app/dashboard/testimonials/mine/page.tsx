import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { TestimonialsPage } from "@/features/testimonials/pages/testimonials-page"

export default function Page() {
  return (
    <PermissionGate permissions="testimonials.read_own">
      <TestimonialsPage view="own" />
    </PermissionGate>
  )
}
