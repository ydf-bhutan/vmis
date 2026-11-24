export type Assignment = {
  kind: "ORGANIZATION" | "ADMINISTRATIVE_AREA"
  role: string
  organization: string | null
  dzongkhag: string | null
}
export type ReviewStatus =
  "DRAFT" | "PENDING" | "APPROVED" | "CHANGES_REQUESTED" | "REJECTED"
export type Revision = {
  id: string
  number: number
  portrait_file_id: string | null
  introduction: string
  quote: string | null
  status: ReviewStatus
  feedback: string | null
  created_at: string
}
export type PublicCoordinator = {
  id: string
  name: string
  assignments: Assignment[]
  portrait_url: string
  introduction: string
  quote: string | null
}
export type ProfileSummary = {
  id: string
  name: string
  avatar_file_id?: string | null
  assignments: Assignment[]
  version: number
  visibility: "PUBLISHED" | "NOT_PUBLISHED"
  review_status: ReviewStatus
}
export type Profile = ProfileSummary & {
  draft: Revision | null
  published: Revision | null
  history: {
    id: string
    action: string
    feedback: string | null
    created_at: string
    revision_id: string | null
  }[]
}
export type Content = {
  version: number
  portrait_file_id: string | null
  introduction: string
  quote: string | null
}
