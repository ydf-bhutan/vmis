import type { TestimonialStatus } from "../types/testimonial"

export const testimonialStatusOptions = [
  { value: "ALL", label: "All statuses" },
  { value: "PENDING", label: "Awaiting review" },
  { value: "PUBLISHED", label: "Published" },
  { value: "REJECTED", label: "Rejected" },
  { value: "UNPUBLISHED", label: "Unpublished" },
  { value: "WITHDRAWN", label: "Withdrawn" },
]

export function testimonialStatusLabel(status: TestimonialStatus) {
  return (
    testimonialStatusOptions.find((option) => option.value === status)?.label ??
    status
  )
}
