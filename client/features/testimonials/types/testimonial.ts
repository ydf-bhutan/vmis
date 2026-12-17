export type TestimonialStatus =
  "PENDING" | "PUBLISHED" | "REJECTED" | "UNPUBLISHED" | "WITHDRAWN"

export type TestimonialSummary = {
  id: string
  /** ADDED: staff added it for someone without an account. */
  source: "SUBMITTED" | "ADDED"
  submitter_user_id: string | null
  /** The author's name: from their account, or as staff entered it. */
  submitter_name: string
  submitter_email: string | null
  /** The author's role, e.g. Volunteer or what staff entered. */
  user_type: string
  title: string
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
  lessons_learned: string | null
  added_by_name: string | null
  consent_confirmed_at: string | null
  status_changed_by_user_id: string | null
  status_changed_by_name: string | null
  status_changed_at: string | null
  status_events: TestimonialStatusEvent[]
}

export type TestimonialInput = {
  title: string
  experience_description: string
  lessons_learned: string
}

export type StaffTestimonialInput = {
  author_name: string
  author_role: string
  title: string
  quote: string
  consent_confirmed: true
  publish: boolean
}

export type TestimonialFilters = {
  page: number
  search: string
  status: TestimonialStatus | "ALL"
  user_type:
    | "ALL"
    | "VOLUNTEER"
    | "CLUSTER_COORDINATOR"
    | "DZONGKHAG_COORDINATOR"
    | "ADDED"
  sort_order: "asc" | "desc"
  submitted_from?: string
  submitted_to?: string
}

export type PublicTestimonial = {
  id: string
  quote: string
  name: string
  role: string
}
