import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { TestimonialDetailPage } from "@/features/testimonials/pages/testimonial-detail-page"

export default async function Page({
  params,
}: {
  params: Promise<{ testimonialId: string }>
}) {
  const { testimonialId } = await params
  return (
    <PermissionGate permissions="testimonials.read_own">
      <TestimonialDetailPage id={testimonialId} view="own" />
    </PermissionGate>
  )
}
