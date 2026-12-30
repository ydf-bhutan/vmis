import type { OrganizationRequest as SubmittedRequest } from "@/features/registration/types/api"
import type {
  RelatedDetails,
  RecordMetadata,
  WorkflowAction,
  ReviewStatus,
} from "@/features/management/lib/workflow"
import type { PaginationParams } from "@/lib/api/types"
export type OrganizationRequest = SubmittedRequest &
  RecordMetadata &
  RelatedDetails & {
    applicant_user_id: string | null
    status: ReviewStatus
    submitted_at: string
    reviewed_by_user_id: string | null
    reviewed_at: string | null
    review_comment: string | null
    actions: WorkflowAction[]
  }
export type OrganizationRequestFilters = PaginationParams & {
  search?: string
  status?: string
  organization_type_id?: string
  location_id?: string
  submitted_from?: string
  submitted_to?: string
}
