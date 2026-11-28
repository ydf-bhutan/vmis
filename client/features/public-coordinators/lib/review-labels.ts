import type { ReviewStatus } from "../types"

export const reviewLabels: Record<ReviewStatus, string> = {
  DRAFT: "Draft",
  PENDING: "Pending review",
  APPROVED: "Approved",
  CHANGES_REQUESTED: "Changes requested",
  REJECTED: "Rejected",
}
