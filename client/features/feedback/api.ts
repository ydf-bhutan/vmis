import {
  authenticatedApiBlobRequest,
  authenticatedApiRequest as request,
} from "@/lib/api/authenticated-request"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import type {
  FeedbackAnalytics,
  FeedbackAnswerInput,
  FeedbackFilters,
  FeedbackForm,
  FeedbackQuestionDraft,
  FeedbackSettings,
  FeedbackSubmission,
  FeedbackSubmissionSummary,
  QualitativeFeedback,
  QualitativeFeedbackFilters,
  FeedbackView,
} from "./types"

function filterParams(filters: FeedbackFilters, includePage = true) {
  const params = new URLSearchParams()
  if (includePage) {
    params.set("page", String(filters.page))
    params.set("page_size", "10")
  }
  if (filters.search) params.set("search", filters.search)
  if (filters.role_code) params.set("role_code", filters.role_code)
  if (filters.submitted_from)
    params.set(
      "submitted_from",
      new Date(`${filters.submitted_from}T00:00:00`).toISOString()
    )
  if (filters.submitted_to)
    params.set(
      "submitted_to",
      new Date(`${filters.submitted_to}T23:59:59`).toISOString()
    )
  params.set("sort_by", filters.sort_by)
  params.set("sort_order", filters.sort_order)
  return params
}

function qualitativeFilterParams(filters: QualitativeFeedbackFilters) {
  const params = new URLSearchParams({
    page: String(filters.page),
    page_size: "10",
  })
  if (filters.search) params.set("search", filters.search)
  if (filters.question_key) params.set("question_key", filters.question_key)
  if (filters.role_code) params.set("role_code", filters.role_code)
  if (filters.submitted_from)
    params.set(
      "submitted_from",
      new Date(`${filters.submitted_from}T00:00:00`).toISOString()
    )
  if (filters.submitted_to)
    params.set(
      "submitted_to",
      new Date(`${filters.submitted_to}T23:59:59`).toISOString()
    )
  params.set("sort_order", filters.sort_order)
  return params
}

export async function getFeedbackForm(signal?: AbortSignal) {
  return (
    await request<ApiResponse<FeedbackForm>>("/api/v1/feedback/form", {
      signal,
    })
  ).data
}

export async function submitFeedback(input: {
  form_version_id: string
  request_id: string
  answers: FeedbackAnswerInput[]
}) {
  return (
    await request<ApiResponse<FeedbackSubmission>>(
      "/api/v1/feedback/submissions",
      { method: "POST", body: JSON.stringify(input) }
    )
  ).data
}

export function listFeedbackSubmissions(
  filters: FeedbackFilters,
  signal?: AbortSignal
) {
  return request<PaginatedApiResponse<FeedbackSubmissionSummary>>(
    `/api/v1/admin/feedback/submissions?${filterParams(filters)}`,
    { signal }
  )
}

export async function getFeedbackSubmission(id: string, signal?: AbortSignal) {
  return (
    await request<ApiResponse<FeedbackSubmission>>(
      `/api/v1/admin/feedback/submissions/${encodeURIComponent(id)}`,
      { signal }
    )
  ).data
}

export async function deleteFeedbackSubmission(id: string) {
  await request(
    `/api/v1/admin/feedback/submissions/${encodeURIComponent(id)}`,
    {
      method: "DELETE",
    }
  )
}

export function listMyFeedbackSubmissions(page: number, signal?: AbortSignal) {
  return request<PaginatedApiResponse<FeedbackSubmissionSummary>>(
    `/api/v1/feedback/submissions/me?page=${page}&page_size=10`,
    { signal }
  )
}

export async function getMyFeedbackSubmission(
  id: string,
  signal?: AbortSignal
) {
  return (
    await request<ApiResponse<FeedbackSubmission>>(
      `/api/v1/feedback/submissions/me/${encodeURIComponent(id)}`,
      { signal }
    )
  ).data
}

export async function deleteMyFeedbackSubmission(id: string) {
  await request(`/api/v1/feedback/submissions/me/${encodeURIComponent(id)}`, {
    method: "DELETE",
  })
}

export async function getFeedbackAnalytics(
  filters?: Partial<
    Pick<FeedbackFilters, "submitted_from" | "submitted_to" | "search">
  > & {
    analytics_sort?: "position" | "responses"
    role_code?: string
  },
  signal?: AbortSignal
) {
  const params = new URLSearchParams()
  if (filters?.search) params.set("question_search", filters.search)
  if (filters?.role_code) params.set("role_code", filters.role_code)
  if (filters?.submitted_from)
    params.set(
      "submitted_from",
      new Date(`${filters.submitted_from}T00:00:00`).toISOString()
    )
  if (filters?.submitted_to)
    params.set(
      "submitted_to",
      new Date(`${filters.submitted_to}T23:59:59`).toISOString()
    )
  params.set("sort_order", filters?.analytics_sort ?? "position")
  return (
    await request<ApiResponse<FeedbackAnalytics>>(
      `/api/v1/admin/feedback/analytics?${params}`,
      { signal }
    )
  ).data
}

export function listQualitativeFeedback(
  filters: QualitativeFeedbackFilters,
  signal?: AbortSignal
) {
  return request<PaginatedApiResponse<QualitativeFeedback>>(
    `/api/v1/admin/feedback/qualitative?${qualitativeFilterParams(filters)}`,
    { signal }
  )
}

export async function exportFeedback(
  format: "csv" | "xlsx",
  filters: FeedbackFilters,
  view: FeedbackView
) {
  const params = filterParams(filters, false)
  params.set("format", format)
  params.set("view", view)
  return authenticatedApiBlobRequest(`/api/v1/admin/feedback/export?${params}`)
}

export async function getFeedbackSettings(signal?: AbortSignal) {
  return (
    await request<ApiResponse<FeedbackSettings>>(
      "/api/v1/admin/feedback/settings",
      { signal }
    )
  ).data
}

export async function saveFeedbackSettings(
  expectedVersion: number,
  questions: FeedbackQuestionDraft[]
) {
  return (
    await request<ApiResponse<FeedbackSettings>>(
      "/api/v1/admin/feedback/settings",
      {
        method: "PUT",
        body: JSON.stringify({
          expected_version: expectedVersion,
          questions: questions.map((question, index) => ({
            question_key: question.question_key || null,
            question_type: question.question_type,
            prompt: question.prompt,
            is_required: question.is_required,
            is_active: question.is_active,
            position: index + 1,
            text_limit: question.text_limit,
            metric_key: question.metric_key,
            rating_style: question.rating_style ?? null,
            options: question.options ?? [],
            scale_min: question.scale_min ?? null,
            scale_max: question.scale_max ?? null,
            scale_min_label: question.scale_min_label ?? null,
            scale_max_label: question.scale_max_label ?? null,
          })),
        }),
      }
    )
  ).data
}

export async function publishFeedbackSettings(expectedVersion: number) {
  return (
    await request<ApiResponse<FeedbackSettings>>(
      `/api/v1/admin/feedback/settings/publish?expected_version=${expectedVersion}`,
      { method: "POST" }
    )
  ).data
}
