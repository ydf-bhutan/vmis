import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { TestimonialAddPage } from "@/features/testimonials/pages/testimonial-add-page"

export default function Page() {
  return (
    <PermissionGate
      permissions={["testimonials.read_all", "testimonials.create"]}
    >
      <TestimonialAddPage />
    </PermissionGate>
  )
}
