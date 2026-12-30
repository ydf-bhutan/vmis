import type { Consent } from "@/features/registration/types/api"
import type { ReviewApplicant } from "@/features/volunteers/types/volunteer"
import type {
  RelatedDetails,
  RecordMetadata,
  WorkflowAction,
} from "@/features/management/lib/workflow"
import type { PaginationParams } from "@/lib/api/types"
export type ConsentSummary = RecordMetadata & {
  avatar_file_id?: string | null
  volunteer_name?: string | null
  volunteer_email?: string | null
  organization_name?: string | null
  volunteer_user_id: string | null
  organization_id: string | null
  status: "PENDING" | "VERIFIED" | "REJECTED" | "REVISION_REQUIRED"
  submitted_at: string
  reviewed_at: string | null
}
export type ConsentDetail = Consent &
  ConsentSummary &
  RelatedDetails & {
    applicant?: ReviewApplicant | null
    related_membership_id?: string | null
    can_review?: boolean
    guardian_name: string
    guardian_relationship: string
    guardian_phone: string
    guardian_email: string | null
    reviewed_by_user_id: string | null
    review_comment: string | null
    actions: WorkflowAction[]
  }
export type ConsentFilters = PaginationParams & {
  status?: string
  organization_id?: string
  volunteer_search?: string
  submitted_from?: string
  submitted_to?: string
}
