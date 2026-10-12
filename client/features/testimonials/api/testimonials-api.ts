import { authenticatedApiRequest as request } from "@/lib/api/authenticated-request"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import type {
  Testimonial,
  TestimonialFilters,
  TestimonialInput,
  TestimonialStatus,
  TestimonialSummary,
} from "../types/testimonial"

function params(filters: TestimonialFilters) {
  const search = new URLSearchParams({
    page: String(filters.page),
    page_size: "10",
    search: filters.search,
    sort_order: filters.sort_order,
  })
  if (filters.status !== "ALL") search.set("status", filters.status)
  if (filters.user_type !== "ALL") search.set("user_type", filters.user_type)
  return search
}

export function listTestimonials(
  mode: "admin" | "own",
  filters: TestimonialFilters,
  signal?: AbortSignal
) {
  const base =
    mode === "admin" ? "/api/v1/admin/testimonials" : "/api/v1/testimonials"
  return request<PaginatedApiResponse<TestimonialSummary>>(
    `${base}?${params(filters)}`,
    { signal }
  )
}

export async function getTestimonial(
  mode: "admin" | "own",
  id: string,
  signal?: AbortSignal
) {
  const base =
    mode === "admin" ? "/api/v1/admin/testimonials" : "/api/v1/testimonials"
  return (
    await request<ApiResponse<Testimonial>>(
      `${base}/${encodeURIComponent(id)}`,
      {
        signal,
      }
    )
  ).data
}

export async function createTestimonial(input: TestimonialInput) {
  return (
    await request<ApiResponse<Testimonial>>("/api/v1/testimonials", {
      method: "POST",
      body: JSON.stringify(input),
    })
  ).data
}

export async function testimonialAction(
  id: string,
  action: "publish" | "reject" | "unpublish"
) {
  return (
    await request<ApiResponse<Testimonial>>(
      `/api/v1/admin/testimonials/${encodeURIComponent(id)}/${action}`,
      { method: "POST" }
    )
  ).data
}

export function nextActions(status: TestimonialStatus) {
  if (status === "PUBLISHED") return ["unpublish"] as const
  return ["publish", "reject"] as const
}
