import type { MembershipSummary } from "./membership"
import type { ReviewApplicant } from "@/features/volunteers/types/volunteer"
import type { WorkflowAction } from "@/features/management/lib/workflow"

export type MembershipConsentSummary = {
  id: string
  status: string
  guardian_name: string
  guardian_relationship: string
  submitted_at: string
  reviewed_at: string | null
}

export type MembershipReviewDetail = MembershipSummary & {
  applicant: ReviewApplicant | null
  consent: MembershipConsentSummary | null
  consent_required: boolean
  can_remove?: boolean
  can_review: boolean
  actions: WorkflowAction[]
}
