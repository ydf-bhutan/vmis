import type { Application } from "@/features/registration/types/api"
import type {
  RelatedDetails,
  RecordMetadata,
  WorkflowAction,
  ReviewStatus,
} from "@/features/management/lib/workflow"
import type { PaginationParams } from "@/lib/api/types"
export type CoordinatorApplication = Application &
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
export type Assignment = RecordMetadata &
  RelatedDetails & {
    user_id: string | null
    organization_id: string | null
    administrative_area_id: string | null
    started_at: string
    ended_at: string | null
    is_active: boolean
    assigned_by_user_id: string | null
    source_application_id: string | null
    source: string
  }
export type CoordinatorDirectoryAssignment = {
  id: string
  assignment_type: "ORGANIZATION" | "ADMINISTRATIVE_AREA"
  target_name: string
  started_at: string
  ended_at: string | null
}
export type Coordinator = {
  assignments?: CoordinatorDirectoryAssignment[]
  verified_volunteer_hours?: string | number | null
  verified_coordinator_hours?: string | number | null
  account_status?: string | null
  full_name?: string | null
  id: string
  username: string
  email: string
  avatar_file_id?: string | null
}
export type CoordinatorDetail = {
  user: Coordinator
  roles: string[]
  organization_assignments: Assignment[]
  administrative_area_assignments: Assignment[]
}
export type ScopedClusterCoordinator = {
  verified_volunteer_hours?: string | number | null
  verified_coordinator_hours?: string | number | null
  id: string
  full_name: string
  organization_name: string
  started_at: string
}
export type ApplicationFilters = PaginationParams & {
  applicant_user_id?: string
  search?: string
  status?: string
  review_status?: string
  psea_status?: string
  application_type?: string
  organization_id?: string
  administrative_area_id?: string
  submitted_from?: string
  submitted_to?: string
}
export type CoordinatorFilters = PaginationParams & {
  search?: string
  account_status?: string
  assignment_type?: string
  organization_id?: string
  administrative_area_id?: string
  active?: boolean
}
