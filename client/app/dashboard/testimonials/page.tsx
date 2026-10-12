import { TestimonialsPage } from "@/features/testimonials/pages/testimonials-page"
import { PermissionGate } from "@/features/permissions/components/permission-gate"

export default function Page() {
  return (
    <PermissionGate
      permissions={["testimonials.read_all", "testimonials.read_own"]}
      mode="any"
    >
      <TestimonialsPage />
    </PermissionGate>
  )
}
