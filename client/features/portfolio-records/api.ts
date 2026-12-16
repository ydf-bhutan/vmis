import { authenticatedApiRequest as request } from "@/lib/api/authenticated-request"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import type { WorkflowAction } from "@/features/management/lib/workflow"

export type RecordKind = "SKILL" | "ACHIEVEMENT"
export type ReviewDestination =
  "COORDINATOR" | "ORGANIZATION_COORDINATOR" | "AREA_COORDINATOR" | "ADMIN"
export type ReviewPolicy = {
  kind: RecordKind
  verification_required: boolean
  review_destination: ReviewDestination
  version: number
  updated_at?: string
}
export type ReviewPolicies = { policies: ReviewPolicy[] }
export const reviewSettingsEndpoint = "/api/v1/admin/portfolio-review-settings"
export async function getReviewPolicies(admin: boolean, signal?: AbortSignal) {
  return (
    await request<ApiResponse<ReviewPolicies>>(
      admin ? reviewSettingsEndpoint : "/api/v1/me/portfolio-records/policy",
      { signal }
    )
  ).data
}
export async function saveReviewPolicies(data: ReviewPolicies) {
  return (
    await request<ApiResponse<ReviewPolicies>>(reviewSettingsEndpoint, {
      method: "PUT",
      body: JSON.stringify({
        policies: data.policies.map(
          ({ kind, verification_required, review_destination, version }) => ({
            kind,
            verification_required,
            review_destination,
            version,
          })
        ),
      }),
    })
  ).data
}
export type RecordStatus =
  | "PENDING"
  | "REVISION_REQUIRED"
  | "APPROVED"
  | "PUBLISHED"
  | "REJECTED"
  | "WITHDRAWN"
export type EvidenceRecord = {
  verification_required: boolean
  review_destination: ReviewDestination
  policy_version: number
  id: string
  user_id: string
  kind: RecordKind
  skill_id: string | null
  skill_name: string | null
  category_id: string | null
  category_name: string | null
  title: string
  description: string | null
  issuer: string | null
  achieved_on: string | null
  status: RecordStatus
  version: number
  submitted_at: string
  reviewed_at: string | null
  review_comment: string | null
  review_comment_html: string | null
  document_file_id: string
  document_name: string
  applicant_name: string
  applicant_email: string | null
  applicant_avatar_file_id: string | null
  can_review: boolean
  actions: WorkflowAction[]
}
export type AchievementCategory = {
  id: string
  name: string
  description: string | null
  entry_limit: number
  is_active: boolean
  used: number
}
export type ApprovedRecord = Pick<
  EvidenceRecord,
  "id" | "kind" | "title" | "category_name" | "issuer" | "achieved_on"
> & { is_verified?: boolean; description?: EvidenceRecord["description"] }
export type CategoryInput = Omit<AchievementCategory, "id" | "used">
export type Submission = Pick<
  EvidenceRecord,
  | "kind"
  | "skill_id"
  | "category_id"
  | "title"
  | "description"
  | "issuer"
  | "achieved_on"
  | "document_file_id"
>
export const recordBase = (staff: boolean) =>
  `/api/v1/${staff ? "" : "me/"}portfolio-records`
export const workspacePath = (staff: boolean) =>
  `/dashboard/${staff ? "skills-achievements-review" : "my-skills-achievements"}`
export function listRecords(
  staff: boolean,
  filters: Record<string, string | number>,
  signal?: AbortSignal
) {
  const query = new URLSearchParams(
    Object.entries(filters)
      .filter(([, v]) => v !== "")
      .map(([k, v]) => [k, String(v)])
  )
  return request<PaginatedApiResponse<EvidenceRecord>>(
    `${recordBase(staff)}?${query}`,
    { signal }
  )
}
export async function getRecord(
  id: string,
  staff: boolean,
  signal?: AbortSignal
) {
  return (
    await request<ApiResponse<EvidenceRecord>>(
      `${recordBase(staff)}/${encodeURIComponent(id)}`,
      { signal }
    )
  ).data
}
export async function submitRecord(
  data: Submission,
  requestId: string,
  existing?: EvidenceRecord
) {
  return (
    await request<ApiResponse<EvidenceRecord>>(
      `${recordBase(false)}${existing ? `/${encodeURIComponent(existing.id)}/resubmit` : ""}`,
      {
        method: existing ? "PUT" : "POST",
        body: JSON.stringify({
          ...data,
          ...(existing
            ? { version: existing.version }
            : { request_id: requestId }),
        }),
      }
    )
  ).data
}
export async function recordDecision(
  row: EvidenceRecord,
  action: "approve" | "request_revision" | "reject",
  comment: string
) {
  return request<ApiResponse<EvidenceRecord>>(
    `${recordBase(true)}/${encodeURIComponent(row.id)}/decision`,
    {
      method: "POST",
      body: JSON.stringify({
        action,
        version: row.version,
        comment: comment || null,
      }),
    }
  )
}
export function withdrawRecord(row: EvidenceRecord) {
  return request<ApiResponse<EvidenceRecord>>(
    `${recordBase(false)}/${encodeURIComponent(row.id)}/withdraw`,
    { method: "POST", body: JSON.stringify({ version: row.version }) }
  )
}
export function searchSkills(
  search: string,
  page: number,
  signal?: AbortSignal
) {
  return request<PaginatedApiResponse<{ id: string; name: string }>>(
    `${recordBase(false)}/options/skills?search=${encodeURIComponent(search)}&page=${page}&page_size=20`,
    { signal }
  )
}
export async function ownCategories(signal?: AbortSignal) {
  return (
    await request<ApiResponse<AchievementCategory[]>>(
      `${recordBase(false)}/options/categories`,
      { signal }
    )
  ).data
}
export function listCategories(
  page: number,
  search: string,
  signal?: AbortSignal
) {
  return request<PaginatedApiResponse<AchievementCategory>>(
    `/api/v1/achievement-categories?page=${page}&page_size=20&search=${encodeURIComponent(search)}`,
    { signal }
  )
}
export async function getCategory(id: string, signal?: AbortSignal) {
  return (
    await request<ApiResponse<AchievementCategory>>(
      `/api/v1/achievement-categories/${encodeURIComponent(id)}`,
      { signal }
    )
  ).data
}
export function saveCategory(data: CategoryInput, id?: string) {
  return request<ApiResponse<AchievementCategory>>(
    `/api/v1/achievement-categories${id ? `/${encodeURIComponent(id)}` : ""}`,
    { method: id ? "PUT" : "POST", body: JSON.stringify(data) }
  )
}

export function setAchievementCategoryActive(id: string, isActive: boolean) {
  return request<ApiResponse<AchievementCategory>>(
    `/api/v1/achievement-categories/${encodeURIComponent(id)}/status`,
    { method: "PATCH", body: JSON.stringify({ is_active: isActive }) }
  )
}
