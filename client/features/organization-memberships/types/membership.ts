import type { Membership as SubmittedMembership } from "@/features/registration/types/api"
import type { RecordMetadata } from "@/features/management/lib/workflow"
export type Membership = SubmittedMembership &
  RecordMetadata & {
    user_id: string | null
    membership_type: string
    status: "PENDING" | "ACTIVE" | "INACTIVE" | "LEFT" | "REMOVED"
    joined_at: string | null
    left_at: string | null
    approved_by_user_id: string | null
  }
