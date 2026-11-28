import { TestimonialDetailPage } from "@/features/testimonials/pages/testimonial-detail-page"
import { PermissionGate } from "@/features/permissions/components/permission-gate"

export default async function Page({
  params,
}: {
  params: Promise<{ testimonialId: string }>
}) {
  const { testimonialId } = await params
  return (
    <PermissionGate
      permissions={["testimonials.read_all", "testimonials.read_own"]}
      mode="any"
    >
      <TestimonialDetailPage id={testimonialId} />
    </PermissionGate>
  )
}
