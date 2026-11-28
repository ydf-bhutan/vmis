export type TestimonialStatus =
  "PENDING" | "PUBLISHED" | "REJECTED" | "UNPUBLISHED" | "WITHDRAWN"

export type TestimonialSummary = {
  id: string
  submitter_user_id: string
  submitter_name: string
  submitter_email: string
  user_type: string
  title: string
  related_activity: string | null
  status: TestimonialStatus
  created_at: string
  updated_at: string
  published_at: string | null
  deleted_at?: string | null
}

export type TestimonialStatusEvent = {
  id: string
  actor_user_id: string | null
  actor_name: string | null
  from_status: TestimonialStatus | null
  to_status: TestimonialStatus
  created_at: string
}

export type Testimonial = TestimonialSummary & {
  experience_description: string
  lessons_learned: string
  status_changed_by_user_id: string | null
  status_changed_by_name: string | null
  status_changed_at: string | null
  status_events: TestimonialStatusEvent[]
}

export type TestimonialInput = {
  title: string
  related_activity?: string | null
  experience_description: string
  lessons_learned: string
}

export type TestimonialFilters = {
  page: number
  search: string
  status: TestimonialStatus | "ALL"
  user_type:
    "ALL" | "VOLUNTEER" | "CLUSTER_COORDINATOR" | "DZONGKHAG_COORDINATOR"
  sort_order: "asc" | "desc"
  submitted_from?: string
  submitted_to?: string
  related_activity?: string
}

export type PublicTestimonial = {
  id: string
  quote: string
  name: string
  role: string
}
