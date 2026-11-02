import type { Membership as SubmittedMembership } from "@/features/registration/types/api"
import type { RecordMetadata } from "@/features/management/lib/workflow"
export type Membership = SubmittedMembership &
  RecordMetadata & {
    user_id: string | null
    membership_type: string
    status:
      | "PENDING"
      | "REVISION_REQUIRED"
      | "REJECTED"
      | "ACTIVE"
      | "INACTIVE"
      | "LEFT"
      | "REMOVED"
    version: number
    reviewed_at: string | null
    review_comment: string | null
    review_comment_html: string | null
    application_message_html?: string | null
    joined_at: string | null
    left_at: string | null
    approved_by_user_id: string | null
  }

export type MembershipSummary = Membership & {
  avatar_file_id?: string | null
  organization_name: string
  applicant_name: string
  applicant_email: string | null
}
